"""Business card and template REST endpoints."""

from typing import List, Optional

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.models import CardTemplate, User
from app.schemas.card import (
    BusinessCardCreate,
    BusinessCardOut,
    BusinessCardUpdate,
    CardRevisionOut,
    CardTemplateOut,
)
from app.services import card_service
from app.utils.validators import save_uploaded_image

router = APIRouter(tags=["Business Cards"])


@router.get("/api/templates", response_model=List[CardTemplateOut])
def list_templates(db: Session = Depends(get_db)):
    return db.query(CardTemplate).filter(CardTemplate.is_active.is_(True)).all()


@router.post("/api/cards", response_model=BusinessCardOut, status_code=status.HTTP_201_CREATED)
def create_business_card(
    payload: BusinessCardCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return card_service.create_card(db, current_user, payload)


@router.get("/api/cards", response_model=List[BusinessCardOut])
def list_my_cards(
    search: Optional[str] = Query(default=None),
    status_filter: Optional[str] = Query(default=None, alias="status"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return card_service.list_user_cards(db, current_user, search, status_filter)


@router.get("/api/cards/{card_id}", response_model=BusinessCardOut)
def get_card(
    card_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    card = card_service.get_owned_card(db, card_id, current_user)
    return card_service._card_to_out(card)


@router.put("/api/cards/{card_id}", response_model=BusinessCardOut)
def update_card(
    card_id: int,
    payload: BusinessCardUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    card = card_service.get_owned_card(db, card_id, current_user)
    return card_service.update_card(db, card, payload)


@router.delete("/api/cards/{card_id}")
def delete_card(
    card_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    card = card_service.get_owned_card(db, card_id, current_user)
    db.delete(card)
    db.commit()
    return {"message": "Business card deleted successfully."}


@router.post("/api/cards/{card_id}/duplicate", response_model=BusinessCardOut, status_code=status.HTTP_201_CREATED)
def duplicate_card(
    card_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    card = card_service.get_owned_card(db, card_id, current_user)
    return card_service.duplicate_card(db, current_user, card)


@router.post("/api/cards/{card_id}/publish", response_model=BusinessCardOut)
def publish_card(
    card_id: int,
    publish: bool = Query(default=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    card = card_service.get_owned_card(db, card_id, current_user)
    card.status = "published" if publish else "draft"
    db.commit()
    db.refresh(card)
    return card_service._card_to_out(card)


@router.get("/api/cards/{card_id}/revisions", response_model=List[CardRevisionOut])
def get_card_revisions(
    card_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    card = card_service.get_owned_card(db, card_id, current_user)
    return card.revisions


@router.post("/api/cards/{card_id}/upload-image")
async def upload_card_image(
    card_id: int,
    kind: str = Query(default="photo", pattern="^(photo|logo)$"),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    card = card_service.get_owned_card(db, card_id, current_user)
    rel_url, _ = await save_uploaded_image(file, "cards")
    if kind == "photo":
        card.profile_photo_url = rel_url
    else:
        card.company_logo_url = rel_url
    db.commit()
    return {"url": rel_url, "kind": kind}
