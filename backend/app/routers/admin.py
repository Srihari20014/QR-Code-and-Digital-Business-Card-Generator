"""Admin and Super Admin management, moderation, platform analytics, and audit log endpoints."""

from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.core.rate_limit import client_ip
from app.core.security import hash_password, validate_password_strength
from app.database.session import get_db
from app.models.models import (
    AuditLog,
    BusinessCard,
    Campaign,
    CampaignQRCode,
    CardTemplate,
    QRCode,
    QRScanEvent,
    Subscription,
    User,
    UserProfile,
)
from app.schemas.admin import (
    AdminCardModerationRequest,
    AdminDashboardOut,
    AdminPlatformAnalyticsOut,
    AdminQRStatusRequest,
    AdminUserRoleUpdate,
    AdminUserStatusUpdate,
    AdminUserSubscriptionUpdate,
    AuditLogOut,
    CreateAdminRequest,
    PlatformCampaignItem,
    PlatformTrendPoint,
    PopularTemplateItem,
)
from app.schemas.auth import UserSummary
from app.schemas.card import BusinessCardOut
from app.schemas.qr import QRCodeOut
from app.services import auth_service, card_service, qr_service

router = APIRouter(prefix="/api/admin", tags=["Admin Portal"])


@router.get("/dashboard", response_model=AdminDashboardOut)
def admin_dashboard(
    current_admin: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    week_ago = now - timedelta(days=7)

    total_users = db.query(User).count()
    active_users = db.query(User).filter(User.status == "active").count()
    suspended_users = db.query(User).filter(User.status == "suspended").count()
    new_regs = db.query(User).filter(User.created_at >= week_ago).count()

    total_cards = db.query(BusinessCard).count()
    published_cards = db.query(BusinessCard).filter(BusinessCard.status == "published").count()
    reported_cards = db.query(BusinessCard).filter(BusinessCard.is_reported.is_(True)).count()

    total_qrs = db.query(QRCode).count()
    active_qrs = db.query(QRCode).filter(QRCode.status == "active").count()
    total_scans = db.query(QRScanEvent).count()

    logs = db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(15).all()
    return AdminDashboardOut(
        total_users=total_users,
        active_users=active_users,
        suspended_users=suspended_users,
        new_registrations_7d=new_regs,
        total_cards=total_cards,
        published_cards=published_cards,
        reported_cards=reported_cards,
        total_qrs=total_qrs,
        active_qrs=active_qrs,
        total_scan_requests=total_scans,
        recent_audit_logs=[AuditLogOut.model_validate(l) for l in logs],
    )


@router.get("/users", response_model=List[UserSummary])
def admin_list_users(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_admin: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
):
    q = db.query(User)
    if status_filter:
        q = q.filter(User.status == status_filter)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter((User.full_name.ilike(like)) | (User.email.ilike(like)))
    return q.order_by(User.created_at.desc()).all()


@router.put("/users/{user_id}/status", response_model=UserSummary)
def admin_update_user_status(
    user_id: int,
    payload: AdminUserStatusUpdate,
    request: Request,
    current_admin: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    if target.id == current_admin.id:
        raise HTTPException(status_code=400, detail="You cannot change your own account status.")
    if target.role == "super_admin" and current_admin.role != "super_admin":
        raise HTTPException(status_code=403, detail="Only a Super Admin can modify another Super Admin.")

    target.status = payload.status
    auth_service.log_audit(
        db,
        current_admin.id,
        f"user_status_{payload.status}",
        "user",
        str(target.id),
        payload.reason,
        client_ip(request),
    )
    db.commit()
    db.refresh(target)
    return target


@router.put("/users/{user_id}/subscription")
def admin_update_subscription(
    user_id: int,
    payload: AdminUserSubscriptionUpdate,
    request: Request,
    current_admin: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    sub = db.query(Subscription).filter(Subscription.user_id == target.id).first()
    if not sub:
        sub = Subscription(user_id=target.id)
        db.add(sub)
    sub.plan_name = payload.plan_name
    sub.max_cards = 500 if payload.plan_name == "premium" else 5
    sub.max_dynamic_qrs = 500 if payload.plan_name == "premium" else 10
    auth_service.log_audit(
        db,
        current_admin.id,
        "subscription_updated",
        "subscription",
        str(target.id),
        f"plan={payload.plan_name}",
        client_ip(request),
    )
    db.commit()
    return {"user_id": target.id, "plan_name": sub.plan_name, "max_cards": sub.max_cards, "max_dynamic_qrs": sub.max_dynamic_qrs}


@router.put("/users/{user_id}/role", response_model=UserSummary)
def superadmin_update_role(
    user_id: int,
    payload: AdminUserRoleUpdate,
    request: Request,
    current_super: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    target = db.query(User).filter(User.id == user_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="User not found.")
    if target.id == current_super.id:
        raise HTTPException(status_code=400, detail="Cannot change your own role.")
    target.role = payload.role
    auth_service.log_audit(
        db,
        current_super.id,
        "role_changed",
        "user",
        str(target.id),
        f"new_role={payload.role}",
        client_ip(request),
    )
    db.commit()
    db.refresh(target)
    return target


@router.post("/admins", response_model=UserSummary, status_code=status.HTTP_201_CREATED)
def superadmin_create_admin(
    payload: CreateAdminRequest,
    request: Request,
    current_super: User = Depends(require_roles("super_admin")),
    db: Session = Depends(get_db),
):
    err = validate_password_strength(payload.password)
    if err:
        raise HTTPException(status_code=400, detail=err)
    email_norm = payload.email.strip().lower()
    if db.query(User).filter(User.email == email_norm).first():
        raise HTTPException(status_code=409, detail="Email already exists.")

    admin_user = User(
        full_name=payload.full_name.strip(),
        email=email_norm,
        password_hash=hash_password(payload.password),
        role=payload.role,
        status="active",
        is_email_verified=True,
    )
    db.add(admin_user)
    db.flush()
    db.add(UserProfile(user_id=admin_user.id, job_title="Platform Administrator"))
    db.add(Subscription(user_id=admin_user.id, plan_name="premium", max_cards=999, max_dynamic_qrs=999))
    auth_service.log_audit(
        db,
        current_super.id,
        "admin_created",
        "user",
        str(admin_user.id),
        f"role={payload.role}",
        client_ip(request),
    )
    db.commit()
    db.refresh(admin_user)
    return admin_user


@router.get("/cards", response_model=List[BusinessCardOut])
def admin_list_cards(
    reported_only: bool = Query(default=False),
    current_admin: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
):
    q = db.query(BusinessCard)
    if reported_only:
        q = q.filter(BusinessCard.is_reported.is_(True))
    return [card_service._card_to_out(c) for c in q.order_by(BusinessCard.updated_at.desc()).all()]


@router.put("/cards/{card_id}/moderate", response_model=BusinessCardOut)
def admin_moderate_card(
    card_id: int,
    payload: AdminCardModerationRequest,
    request: Request,
    current_admin: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
):
    card = db.query(BusinessCard).filter(BusinessCard.id == card_id).first()
    if not card:
        raise HTTPException(status_code=404, detail="Business card not found.")
    if payload.action == "unpublish":
        card.status = "inactive"
    elif payload.action == "publish":
        card.status = "published"
    elif payload.action == "clear_report":
        card.is_reported = False
        card.report_reason = None
    elif payload.action == "remove":
        card.status = "moderated_removed"
        card.is_reported = False

    auth_service.log_audit(
        db,
        current_admin.id,
        f"card_moderated_{payload.action}",
        "business_card",
        str(card.id),
        payload.reason,
        client_ip(request),
    )
    db.commit()
    db.refresh(card)
    return card_service._card_to_out(card)


@router.get("/qr", response_model=List[QRCodeOut])
def admin_list_qrs(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_admin: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
):
    q = db.query(QRCode)
    if status_filter:
        q = q.filter(QRCode.status == status_filter)
    return [qr_service._qr_to_out(item) for item in q.order_by(QRCode.created_at.desc()).all()]


@router.put("/qr/{qr_id}/status", response_model=QRCodeOut)
def admin_update_qr_status(
    qr_id: int,
    payload: AdminQRStatusRequest,
    request: Request,
    current_admin: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
):
    qr = db.query(QRCode).filter(QRCode.id == qr_id).first()
    if not qr:
        raise HTTPException(status_code=404, detail="QR code not found.")
    qr.status = payload.status
    auth_service.log_audit(
        db,
        current_admin.id,
        f"qr_status_{payload.status}",
        "qr_code",
        str(qr.id),
        payload.reason,
        client_ip(request),
    )
    db.commit()
    db.refresh(qr)
    return qr_service._qr_to_out(qr)


@router.get("/audit-logs", response_model=List[AuditLogOut])
def admin_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    current_admin: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
):
    return db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()


@router.get("/analytics", response_model=AdminPlatformAnalyticsOut)
def admin_platform_analytics(
    days: int = Query(default=14, ge=1, le=90),
    current_admin: User = Depends(require_roles("admin", "super_admin")),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)
    day_ago = now - timedelta(days=1)
    month_ago = now - timedelta(days=30)
    since = now - timedelta(days=days)

    def _utc(dt: Optional[datetime]) -> Optional[datetime]:
        if dt is None:
            return None
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)

    users = db.query(User).all()
    dau = sum(1 for u in users if u.last_login_at and _utc(u.last_login_at) >= day_ago)
    mau = sum(1 for u in users if u.last_login_at and _utc(u.last_login_at) >= month_ago)

    cards = db.query(BusinessCard).all()
    qrs = db.query(QRCode).all()
    scans = db.query(QRScanEvent).filter(QRScanEvent.scanned_at >= since).all()

    trend_map = {}
    for offset in range(days):
        d = (now - timedelta(days=offset)).strftime("%Y-%m-%d")
        trend_map[d] = {"reg": 0, "cards": 0, "qrs": 0, "scans": 0}

    for u in users:
        c_at = _utc(u.created_at)
        if c_at and c_at >= since:
            d = c_at.strftime("%Y-%m-%d")
            if d in trend_map:
                trend_map[d]["reg"] += 1
    for c in cards:
        c_at = _utc(c.created_at)
        if c_at and c_at >= since:
            d = c_at.strftime("%Y-%m-%d")
            if d in trend_map:
                trend_map[d]["cards"] += 1
    for q in qrs:
        c_at = _utc(q.created_at)
        if c_at and c_at >= since:
            d = c_at.strftime("%Y-%m-%d")
            if d in trend_map:
                trend_map[d]["qrs"] += 1
    for s in scans:
        s_at = _utc(s.scanned_at)
        if s_at:
            d = s_at.strftime("%Y-%m-%d")
            if d in trend_map:
                trend_map[d]["scans"] += 1

    trends = [
        PlatformTrendPoint(
            date=k,
            registrations=v["reg"],
            cards_created=v["cards"],
            qrs_created=v["qrs"],
            scans=v["scans"],
        )
        for k, v in sorted(trend_map.items())
    ]

    tpl_lookup = {t.id: t.name for t in db.query(CardTemplate).all()}
    tpl_counts = Counter(tpl_lookup.get(c.template_id, "Custom") for c in cards)
    popular_templates = [
        PopularTemplateItem(template_name=name, card_count=cnt)
        for name, cnt in tpl_counts.most_common(6)
    ]

    qr_scans_map = {q.id: q.scan_count for q in qrs}
    camps = db.query(Campaign).all()
    top_campaigns = []
    for cp in camps:
        links = db.query(CampaignQRCode).filter(CampaignQRCode.campaign_id == cp.id).all()
        tot = sum(qr_scans_map.get(lk.qr_code_id, 0) for lk in links)
        top_campaigns.append(
            PlatformCampaignItem(campaign_name=cp.name, category=cp.category, total_scans=tot)
        )
    top_campaigns.sort(key=lambda x: x.total_scans, reverse=True)

    return AdminPlatformAnalyticsOut(
        daily_active_users=dau,
        monthly_active_users=mau,
        trends=trends,
        popular_templates=popular_templates,
        top_campaigns=top_campaigns[:8],
    )
