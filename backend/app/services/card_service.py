"""Business card CRUD, versioning, privacy filtering, and vCard generation."""

from typing import List, Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.security import generate_slug, hash_password
from app.models.models import (
    BusinessCard,
    CardRevision,
    CardSocialLink,
    Subscription,
    User,
)
from app.schemas.card import (
    BusinessCardCreate,
    BusinessCardOut,
    BusinessCardUpdate,
    PublicBusinessCardOut,
    SocialLinkOut,
)
from app.utils.validators import validate_hex_color


def _card_to_out(card: BusinessCard) -> BusinessCardOut:
    out = BusinessCardOut.model_validate(card)
    out.has_password = bool(card.access_password_hash)
    return out


def _snapshot_card(card: BusinessCard) -> dict:
    return {
        "title": card.title,
        "full_name": card.full_name,
        "designation": card.designation,
        "bio": card.bio,
        "company": card.company,
        "mobile_number": card.mobile_number,
        "email": card.email,
        "website": card.website,
        "status": card.status,
        "visibility": card.visibility,
        "theme_mode": card.theme_mode,
        "background_color": card.background_color,
        "accent_color": card.accent_color,
    }


def _check_card_limit(db: Session, user: User) -> None:
    sub = db.query(Subscription).filter(Subscription.user_id == user.id).first()
    max_cards = sub.max_cards if sub else 5
    current_count = db.query(BusinessCard).filter(BusinessCard.user_id == user.id).count()
    if current_count >= max_cards and user.role == "user":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Plan limit reached ({max_cards} business cards). Upgrade to Premium for more cards.",
        )


def create_card(db: Session, user: User, payload: BusinessCardCreate) -> BusinessCardOut:
    _check_card_limit(db, user)
    slug = generate_slug(8)
    while db.query(BusinessCard).filter(BusinessCard.slug == slug).first():
        slug = generate_slug(8)

    card = BusinessCard(
        user_id=user.id,
        template_id=payload.template_id,
        slug=slug,
        title=payload.title.strip(),
        full_name=payload.full_name.strip(),
        designation=payload.designation,
        bio=payload.bio,
        company=payload.company,
        profile_photo_url=payload.profile_photo_url,
        company_logo_url=payload.company_logo_url,
        mobile_number=payload.mobile_number,
        whatsapp_number=payload.whatsapp_number,
        email=payload.email,
        office_phone=payload.office_phone,
        office_address=payload.office_address,
        website=payload.website,
        portfolio_url=payload.portfolio_url,
        theme_mode=payload.theme_mode,
        background_color=validate_hex_color(payload.background_color, "#FFFFFF"),
        accent_color=validate_hex_color(payload.accent_color, "#2563EB"),
        text_color=validate_hex_color(payload.text_color, "#111827"),
        button_color=validate_hex_color(payload.button_color, "#2563EB"),
        font_family=payload.font_family,
        layout_style=payload.layout_style,
        photo_position=payload.photo_position,
        logo_position=payload.logo_position,
        status=payload.status,
        visibility=payload.visibility,
        hide_phone=payload.hide_phone,
        hide_email=payload.hide_email,
        hide_address=payload.hide_address,
        allow_enquiries=payload.allow_enquiries,
        access_password_hash=hash_password(payload.access_password) if payload.access_password else None,
    )
    db.add(card)
    db.flush()

    for idx, link in enumerate(payload.social_links):
        db.add(
            CardSocialLink(
                card_id=card.id,
                platform=link.platform.strip(),
                label=link.label,
                url=link.url.strip(),
                display_order=link.display_order or idx,
            )
        )

    db.add(
        CardRevision(
            card_id=card.id,
            version=1,
            snapshot_json=_snapshot_card(card),
            change_note="Initial creation",
        )
    )
    db.commit()
    db.refresh(card)
    return _card_to_out(card)


def get_owned_card(db: Session, card_id: int, user: User) -> BusinessCard:
    card = db.query(BusinessCard).filter(BusinessCard.id == card_id).first()
    if not card:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Business card not found.")
    if card.user_id != user.id and user.role not in {"admin", "super_admin"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this business card.")
    return card


def list_user_cards(
    db: Session, user: User, search: Optional[str] = None, status_filter: Optional[str] = None
) -> List[BusinessCardOut]:
    query = db.query(BusinessCard).filter(BusinessCard.user_id == user.id)
    if status_filter:
        query = query.filter(BusinessCard.status == status_filter)
    if search:
        like = f"%{search.strip()}%"
        query = query.filter(
            (BusinessCard.title.ilike(like))
            | (BusinessCard.full_name.ilike(like))
            | (BusinessCard.company.ilike(like))
        )
    cards = query.order_by(BusinessCard.updated_at.desc()).all()
    return [_card_to_out(c) for c in cards]


def update_card(db: Session, card: BusinessCard, payload: BusinessCardUpdate) -> BusinessCardOut:
    data = payload.model_dump(exclude_unset=True, exclude={"social_links", "access_password", "clear_access_password", "change_note"})
    for color_key in ("background_color", "accent_color", "text_color", "button_color"):
        if color_key in data and data[color_key] is not None:
            data[color_key] = validate_hex_color(data[color_key], getattr(card, color_key))

    for key, val in data.items():
        setattr(card, key, val)

    if payload.clear_access_password:
        card.access_password_hash = None
    elif payload.access_password:
        card.access_password_hash = hash_password(payload.access_password)

    if payload.social_links is not None:
        db.query(CardSocialLink).filter(CardSocialLink.card_id == card.id).delete()
        for idx, link in enumerate(payload.social_links):
            db.add(
                CardSocialLink(
                    card_id=card.id,
                    platform=link.platform.strip(),
                    label=link.label,
                    url=link.url.strip(),
                    display_order=link.display_order or idx,
                )
            )

    card.version += 1
    db.flush()
    db.add(
        CardRevision(
            card_id=card.id,
            version=card.version,
            snapshot_json=_snapshot_card(card),
            change_note=payload.change_note or f"Updated to version {card.version}",
        )
    )
    db.commit()
    db.refresh(card)
    return _card_to_out(card)


def duplicate_card(db: Session, user: User, card: BusinessCard) -> BusinessCardOut:
    _check_card_limit(db, user)
    new_slug = generate_slug(8)
    clone = BusinessCard(
        user_id=user.id,
        template_id=card.template_id,
        slug=new_slug,
        title=f"{card.title} (Copy)",
        full_name=card.full_name,
        designation=card.designation,
        bio=card.bio,
        company=card.company,
        profile_photo_url=card.profile_photo_url,
        company_logo_url=card.company_logo_url,
        mobile_number=card.mobile_number,
        whatsapp_number=card.whatsapp_number,
        email=card.email,
        office_phone=card.office_phone,
        office_address=card.office_address,
        website=card.website,
        portfolio_url=card.portfolio_url,
        theme_mode=card.theme_mode,
        background_color=card.background_color,
        accent_color=card.accent_color,
        text_color=card.text_color,
        button_color=card.button_color,
        font_family=card.font_family,
        layout_style=card.layout_style,
        photo_position=card.photo_position,
        logo_position=card.logo_position,
        status="draft",
        visibility=card.visibility,
        hide_phone=card.hide_phone,
        hide_email=card.hide_email,
        hide_address=card.hide_address,
        allow_enquiries=card.allow_enquiries,
    )
    db.add(clone)
    db.flush()
    for link in card.social_links:
        db.add(
            CardSocialLink(
                card_id=clone.id,
                platform=link.platform,
                label=link.label,
                url=link.url,
                display_order=link.display_order,
            )
        )
    db.add(
        CardRevision(
            card_id=clone.id,
            version=1,
            snapshot_json=_snapshot_card(clone),
            change_note=f"Duplicated from card #{card.id}",
        )
    )
    db.commit()
    db.refresh(clone)
    return _card_to_out(clone)


def build_public_card_dto(card: BusinessCard) -> PublicBusinessCardOut:
    """Filter private fields according to the owner's privacy preferences."""
    return PublicBusinessCardOut(
        slug=card.slug,
        title=card.title,
        full_name=card.full_name,
        designation=card.designation,
        bio=card.bio,
        company=card.company,
        profile_photo_url=card.profile_photo_url,
        company_logo_url=card.company_logo_url,
        mobile_number=None if card.hide_phone else card.mobile_number,
        whatsapp_number=None if card.hide_phone else card.whatsapp_number,
        email=None if card.hide_email else card.email,
        office_phone=None if card.hide_phone else card.office_phone,
        office_address=None if card.hide_address else card.office_address,
        website=card.website,
        portfolio_url=card.portfolio_url,
        theme_mode=card.theme_mode,
        background_color=card.background_color,
        accent_color=card.accent_color,
        text_color=card.text_color,
        button_color=card.button_color,
        font_family=card.font_family,
        layout_style=card.layout_style,
        photo_position=card.photo_position,
        logo_position=card.logo_position,
        allow_enquiries=card.allow_enquiries,
        password_protected=bool(card.access_password_hash),
        social_links=[SocialLinkOut.model_validate(s) for s in card.social_links],
    )


def generate_vcard_text(card: BusinessCard) -> str:
    """Generate RFC-compatible vCard 3.0 content respecting card privacy toggles."""
    lines = [
        "BEGIN:VCARD",
        "VERSION:3.0",
        f"FN:{card.full_name}",
    ]
    if card.company:
        lines.append(f"ORG:{card.company}")
    if card.designation:
        lines.append(f"TITLE:{card.designation}")
    if not card.hide_phone:
        if card.mobile_number:
            lines.append(f"TEL;TYPE=CELL:{card.mobile_number}")
        if card.office_phone:
            lines.append(f"TEL;TYPE=WORK:{card.office_phone}")
    if not card.hide_email and card.email:
        lines.append(f"EMAIL;TYPE=INTERNET:{card.email}")
    if not card.hide_address and card.office_address:
        lines.append(f"ADR;TYPE=WORK:;;{card.office_address};;;;")
    if card.website:
        lines.append(f"URL:{card.website}")
    if card.bio:
        clean_bio = card.bio.replace("\n", " ").replace("\r", "")
        lines.append(f"NOTE:{clean_bio}")
    lines.append("END:VCARD")
    return "\r\n".join(lines) + "\r\n"
