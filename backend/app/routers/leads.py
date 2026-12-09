"""Public enquiry submission and owner lead management endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
import pandas as pd
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.rate_limit import client_ip, rate_limiter
from app.database.session import get_db
from app.models.models import BusinessCard, ContactLead, Notification, User
from app.schemas.lead import LeadCreateRequest, LeadOut, LeadUpdateRequest

router = APIRouter(tags=["Contact Leads"])


@router.post("/api/public/cards/{slug}/enquiries", response_model=LeadOut, status_code=status.HTTP_201_CREATED)
def submit_public_enquiry(
    slug: str,
    payload: LeadCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    rate_limiter.check(client_ip(request), "public_enquiry", max_requests=10, window_seconds=60)
    if not payload.consent_given:
        raise HTTPException(status_code=400, detail="Consent is required to submit an enquiry.")

    card = db.query(BusinessCard).filter(BusinessCard.slug == slug).first()
    if not card or card.status != "published" or card.visibility == "private":
        raise HTTPException(status_code=404, detail="Business card not found.")
    if not card.allow_enquiries:
        raise HTTPException(status_code=403, detail="Enquiries are disabled for this business card.")

    lead = ContactLead(
        card_id=card.id,
        owner_user_id=card.user_id,
        visitor_name=payload.visitor_name.strip(),
        visitor_email=payload.visitor_email.strip().lower(),
        visitor_phone=payload.visitor_phone.strip() if payload.visitor_phone else None,
        visitor_company=payload.visitor_company.strip() if payload.visitor_company else None,
        message=payload.message.strip(),
        consent_given=payload.consent_given,
        status="new",
    )
    db.add(lead)
    db.add(
        Notification(
            user_id=card.user_id,
            title=f"New enquiry on '{card.title}'",
            message=f"{lead.visitor_name} ({lead.visitor_email}) sent you a message.",
            category="lead",
        )
    )
    db.commit()
    db.refresh(lead)
    return lead


@router.get("/api/leads", response_model=List[LeadOut])
def list_my_leads(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(ContactLead).filter(ContactLead.owner_user_id == current_user.id)
    if status_filter:
        q = q.filter(ContactLead.status == status_filter)
    if search:
        like = f"%{search.strip()}%"
        q = q.filter(
            (ContactLead.visitor_name.ilike(like))
            | (ContactLead.visitor_email.ilike(like))
            | (ContactLead.visitor_company.ilike(like))
        )
    return q.order_by(ContactLead.created_at.desc()).all()


@router.get("/api/leads/export")
def export_leads_csv(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    leads = db.query(ContactLead).filter(ContactLead.owner_user_id == current_user.id).all()
    rows = [
        {
            "id": l.id,
            "card_id": l.card_id,
            "visitor_name": l.visitor_name,
            "visitor_email": l.visitor_email,
            "visitor_phone": l.visitor_phone,
            "visitor_company": l.visitor_company,
            "message": l.message,
            "status": l.status,
            "created_at": l.created_at.isoformat(),
        }
        for l in leads
    ]
    df = pd.DataFrame(rows) if rows else pd.DataFrame(
        columns=["id", "card_id", "visitor_name", "visitor_email", "visitor_phone", "visitor_company", "message", "status", "created_at"]
    )
    return Response(
        content=df.to_csv(index=False).encode("utf-8"),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="contact-leads.csv"'},
    )


@router.put("/api/leads/{lead_id}", response_model=LeadOut)
def update_lead_status(
    lead_id: int,
    payload: LeadUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = (
        db.query(ContactLead)
        .filter(ContactLead.id == lead_id, ContactLead.owner_user_id == current_user.id)
        .first()
    )
    if not lead:
        raise HTTPException(status_code=404, detail="Enquiry not found.")
    lead.status = payload.status
    db.commit()
    db.refresh(lead)
    return lead


@router.delete("/api/leads/{lead_id}")
def delete_lead(
    lead_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    lead = (
        db.query(ContactLead)
        .filter(ContactLead.id == lead_id, ContactLead.owner_user_id == current_user.id)
        .first()
    )
    if not lead:
        raise HTTPException(status_code=404, detail="Enquiry not found.")
    db.delete(lead)
    db.commit()
    return {"message": "Enquiry deleted."}
