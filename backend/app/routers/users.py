"""User account, profile, MFA, notifications, data export, and deletion endpoints."""

from typing import List

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.rate_limit import client_ip
from app.core.security import hash_password, validate_password_strength, verify_password
from app.database.session import get_db
from app.models.models import (
    BusinessCard,
    Campaign,
    ContactLead,
    Notification,
    QRCode,
    Subscription,
    User,
    UserProfile,
)
from app.schemas.auth import (
    ChangePasswordRequest,
    MFASetupResponse,
    MFAVerifyRequest,
    NotificationSchema,
    SubscriptionSchema,
    UpdateMeRequest,
    UserMeResponse,
    UserProfileSchema,
    UserSummary,
)
from app.services import auth_service
from app.utils.validators import save_uploaded_image

router = APIRouter(prefix="/api/users", tags=["Users"])


@router.get("/me", response_model=UserMeResponse)
def get_me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    profile = db.query(UserProfile).filter(UserProfile.user_id == current_user.id).first()
    sub = db.query(Subscription).filter(Subscription.user_id == current_user.id).first()
    return UserMeResponse(
        user=UserSummary.model_validate(current_user),
        profile=UserProfileSchema.model_validate(profile) if profile else None,
        subscription=SubscriptionSchema.model_validate(sub) if sub else None,
    )


@router.put("/me", response_model=UserMeResponse)
def update_me(
    payload: UpdateMeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.full_name is not None:
        current_user.full_name = payload.full_name.strip()
    if payload.mobile_number is not None:
        current_user.mobile_number = payload.mobile_number.strip() or None

    profile = db.query(UserProfile).filter(UserProfile.user_id == current_user.id).first()
    if not profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)

    for field in ("job_title", "company_name", "organization_name", "bio", "website", "location", "timezone_name"):
        val = getattr(payload, field)
        if val is not None:
            setattr(profile, field, val.strip() if isinstance(val, str) else val)

    db.commit()
    db.refresh(current_user)
    db.refresh(profile)
    sub = db.query(Subscription).filter(Subscription.user_id == current_user.id).first()
    return UserMeResponse(
        user=UserSummary.model_validate(current_user),
        profile=UserProfileSchema.model_validate(profile),
        subscription=SubscriptionSchema.model_validate(sub) if sub else None,
    )


@router.post("/me/avatar")
async def upload_avatar(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rel_url, _ = await save_uploaded_image(file, "avatars")
    profile = db.query(UserProfile).filter(UserProfile.user_id == current_user.id).first()
    if not profile:
        profile = UserProfile(user_id=current_user.id)
        db.add(profile)
    profile.avatar_url = rel_url
    db.commit()
    return {"avatar_url": rel_url}


@router.post("/me/change-password")
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect.")
    if payload.new_password != payload.confirm_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="New passwords do not match.")
    err = validate_password_strength(payload.new_password)
    if err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=err)
    current_user.password_hash = hash_password(payload.new_password)
    auth_service.log_audit(db, current_user.id, "password_changed", "user", str(current_user.id), None, client_ip(request))
    db.commit()
    return {"message": "Password updated successfully."}


@router.post("/me/mfa/setup", response_model=MFASetupResponse)
def setup_mfa(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    secret, uri = auth_service.begin_mfa_setup(db, current_user)
    return MFASetupResponse(secret=secret, otpauth_uri=uri)


@router.post("/me/mfa/enable")
def enable_mfa(
    payload: MFAVerifyRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    auth_service.confirm_mfa_setup(db, current_user, payload.code, client_ip(request))
    return {"message": "Two-factor authentication enabled."}


@router.post("/me/mfa/disable")
def disable_mfa(
    payload: MFAVerifyRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    auth_service.disable_mfa(db, current_user, payload.code, client_ip(request))
    return {"message": "Two-factor authentication disabled."}


@router.get("/me/notifications", response_model=List[NotificationSchema])
def list_notifications(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
        .all()
    )


@router.post("/me/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == current_user.id)
        .first()
    )
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    notif.is_read = True
    db.commit()
    return {"message": "Marked as read."}


@router.get("/me/export")
def export_my_data(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Export all personal records (profile, cards, QR codes, campaigns, leads) as JSON."""
    profile = db.query(UserProfile).filter(UserProfile.user_id == current_user.id).first()
    cards = db.query(BusinessCard).filter(BusinessCard.user_id == current_user.id).all()
    qrs = db.query(QRCode).filter(QRCode.user_id == current_user.id).all()
    campaigns = db.query(Campaign).filter(Campaign.user_id == current_user.id).all()
    leads = db.query(ContactLead).filter(ContactLead.owner_user_id == current_user.id).all()

    return {
        "user": {
            "id": current_user.id,
            "full_name": current_user.full_name,
            "email": current_user.email,
            "mobile_number": current_user.mobile_number,
            "role": current_user.role,
            "created_at": current_user.created_at.isoformat(),
        },
        "profile": {
            "job_title": profile.job_title if profile else None,
            "company_name": profile.company_name if profile else None,
            "bio": profile.bio if profile else None,
            "location": profile.location if profile else None,
        },
        "business_cards": [
            {"id": c.id, "slug": c.slug, "title": c.title, "full_name": c.full_name, "status": c.status}
            for c in cards
        ],
        "qr_codes": [
            {"id": q.id, "slug": q.slug, "name": q.name, "qr_type": q.qr_type, "is_dynamic": q.is_dynamic, "scan_count": q.scan_count}
            for q in qrs
        ],
        "campaigns": [{"id": cp.id, "name": cp.name, "category": cp.category, "status": cp.status} for cp in campaigns],
        "leads": [
            {"id": ld.id, "visitor_name": ld.visitor_name, "visitor_email": ld.visitor_email, "status": ld.status}
            for ld in leads
        ],
    }


@router.delete("/me")
def delete_me(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    auth_service.log_audit(db, current_user.id, "account_deleted", "user", str(current_user.id), current_user.email, client_ip(request))
    db.delete(current_user)
    db.commit()
    return {"message": "Account and associated records permanently deleted."}
