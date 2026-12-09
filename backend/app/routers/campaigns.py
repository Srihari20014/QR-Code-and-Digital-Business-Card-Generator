"""Campaign management endpoints."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Response, status
import pandas as pd
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.models import Campaign, CampaignQRCode, QRCode, User
from app.schemas.campaign import CampaignCreate, CampaignOut, CampaignUpdate

router = APIRouter(prefix="/api/campaigns", tags=["Campaigns"])


def _to_out(db: Session, camp: Campaign) -> CampaignOut:
    links = db.query(CampaignQRCode).filter(CampaignQRCode.campaign_id == camp.id).all()
    qr_ids = [lk.qr_code_id for lk in links]
    total_scans = 0
    if qr_ids:
        qrs = db.query(QRCode).filter(QRCode.id.in_(qr_ids)).all()
        total_scans = sum(q.scan_count for q in qrs)
    return CampaignOut(
        id=camp.id,
        user_id=camp.user_id,
        name=camp.name,
        description=camp.description,
        category=camp.category,
        status=camp.status,
        start_date=camp.start_date,
        end_date=camp.end_date,
        qr_code_ids=qr_ids,
        total_scans=total_scans,
        created_at=camp.created_at,
        updated_at=camp.updated_at,
    )


def _sync_qr_links(db: Session, camp: Campaign, user: User, qr_ids: List[int]) -> None:
    db.query(CampaignQRCode).filter(CampaignQRCode.campaign_id == camp.id).delete()
    if not qr_ids:
        return
    valid_qrs = db.query(QRCode).filter(QRCode.id.in_(qr_ids), QRCode.user_id == user.id).all()
    for q in valid_qrs:
        db.add(CampaignQRCode(campaign_id=camp.id, qr_code_id=q.id))


@router.post("", response_model=CampaignOut, status_code=status.HTTP_201_CREATED)
def create_campaign(
    payload: CampaignCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    camp = Campaign(
        user_id=current_user.id,
        name=payload.name.strip(),
        description=payload.description,
        category=payload.category.strip(),
        status=payload.status,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )
    db.add(camp)
    db.flush()
    _sync_qr_links(db, camp, current_user, payload.qr_code_ids)
    db.commit()
    db.refresh(camp)
    return _to_out(db, camp)


@router.get("", response_model=List[CampaignOut])
def list_campaigns(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    camps = (
        db.query(Campaign)
        .filter(Campaign.user_id == current_user.id)
        .order_by(Campaign.created_at.desc())
        .all()
    )
    return [_to_out(db, c) for c in camps]


@router.get("/export")
def export_campaigns(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    camps = db.query(Campaign).filter(Campaign.user_id == current_user.id).all()
    rows = []
    for c in camps:
        out = _to_out(db, c)
        rows.append(
            {
                "id": out.id,
                "name": out.name,
                "category": out.category,
                "status": out.status,
                "qr_count": len(out.qr_code_ids),
                "total_scans": out.total_scans,
                "created_at": out.created_at.isoformat(),
            }
        )
    df = pd.DataFrame(rows) if rows else pd.DataFrame(columns=["id", "name", "category", "status", "qr_count", "total_scans", "created_at"])
    return Response(
        content=df.to_csv(index=False).encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="campaigns-report.csv"'},
    )


@router.put("/{campaign_id}", response_model=CampaignOut)
def update_campaign(
    campaign_id: int,
    payload: CampaignUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    camp = db.query(Campaign).filter(Campaign.id == campaign_id, Campaign.user_id == current_user.id).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    for field in ("name", "description", "category", "status", "start_date", "end_date"):
        val = getattr(payload, field)
        if val is not None:
            setattr(camp, field, val.strip() if isinstance(val, str) else val)
    if payload.qr_code_ids is not None:
        _sync_qr_links(db, camp, current_user, payload.qr_code_ids)
    db.commit()
    db.refresh(camp)
    return _to_out(db, camp)


@router.delete("/{campaign_id}")
def delete_campaign(
    campaign_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    camp = db.query(Campaign).filter(Campaign.id == campaign_id, Campaign.user_id == current_user.id).first()
    if not camp:
        raise HTTPException(status_code=404, detail="Campaign not found.")
    db.delete(camp)
    db.commit()
    return {"message": "Campaign deleted."}
