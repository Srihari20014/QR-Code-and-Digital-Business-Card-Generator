"""Normalized SQLAlchemy ORM models for the QR Code and Digital Business Card Generator."""

from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """Registered platform accounts across super_admin, admin, and user roles."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    mobile_number: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)

    # Roles: super_admin | admin | user
    role: Mapped[str] = mapped_column(String(32), default="user", nullable=False, index=True)
    # Status: active | inactive | suspended
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False, index=True)
    is_email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Optional / Admin MFA (TOTP)
    mfa_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mfa_secret: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    # Login attempt monitoring
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    profile: Mapped[Optional["UserProfile"]] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    business_cards: Mapped[List["BusinessCard"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )
    qr_codes: Mapped[List["QRCode"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )
    campaigns: Mapped[List["Campaign"]] = relationship(
        back_populates="owner", cascade="all, delete-orphan"
    )
    subscription: Mapped[Optional["Subscription"]] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )


class UserProfile(Base):
    """Extended profile details, avatar, and organization info for a user."""

    __tablename__ = "user_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    avatar_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    job_title: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    company_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    organization_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    website: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    location: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    timezone_name: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    user: Mapped["User"] = relationship(back_populates="profile")


class CardTemplate(Base):
    """Prebuilt visual templates for digital business cards."""

    __tablename__ = "card_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    category: Mapped[str] = mapped_column(String(50), nullable=False)  # minimal, corporate, creative, student
    description: Mapped[str] = mapped_column(String(255), nullable=False)
    theme_mode: Mapped[str] = mapped_column(String(16), default="light", nullable=False)
    background_color: Mapped[str] = mapped_column(String(32), default="#FFFFFF", nullable=False)
    accent_color: Mapped[str] = mapped_column(String(32), default="#2563EB", nullable=False)
    text_color: Mapped[str] = mapped_column(String(32), default="#111827", nullable=False)
    button_color: Mapped[str] = mapped_column(String(32), default="#2563EB", nullable=False)
    font_family: Mapped[str] = mapped_column(String(64), default="Inter", nullable=False)
    layout_style: Mapped[str] = mapped_column(String(32), default="centered", nullable=False)
    is_premium: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class BusinessCard(Base):
    """Digital business card entity with contact info, theme customization, and privacy settings."""

    __tablename__ = "business_cards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    template_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("card_templates.id", ondelete="SET NULL"), nullable=True
    )
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)

    # Personal & Brand Info
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    designation: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    bio: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    company: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    profile_photo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    company_logo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Contact Info
    mobile_number: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    whatsapp_number: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    office_phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    office_address: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    website: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    portfolio_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Design Customization
    theme_mode: Mapped[str] = mapped_column(String(16), default="light", nullable=False)
    background_color: Mapped[str] = mapped_column(String(32), default="#FFFFFF", nullable=False)
    accent_color: Mapped[str] = mapped_column(String(32), default="#2563EB", nullable=False)
    text_color: Mapped[str] = mapped_column(String(32), default="#111827", nullable=False)
    button_color: Mapped[str] = mapped_column(String(32), default="#2563EB", nullable=False)
    font_family: Mapped[str] = mapped_column(String(64), default="Inter", nullable=False)
    layout_style: Mapped[str] = mapped_column(String(32), default="centered", nullable=False)
    photo_position: Mapped[str] = mapped_column(String(32), default="top-center", nullable=False)
    logo_position: Mapped[str] = mapped_column(String(32), default="top-right", nullable=False)

    # Publishing & Privacy
    # status: draft | published | inactive | moderated_removed
    status: Mapped[str] = mapped_column(String(32), default="draft", nullable=False, index=True)
    # visibility: public | private | unlisted
    visibility: Mapped[str] = mapped_column(String(32), default="public", nullable=False)
    hide_phone: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    hide_email: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    hide_address: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    allow_enquiries: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    access_password_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Moderation / Stats
    is_reported: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    report_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    view_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    owner: Mapped["User"] = relationship(back_populates="business_cards")
    social_links: Mapped[List["CardSocialLink"]] = relationship(
        back_populates="card", cascade="all, delete-orphan", order_by="CardSocialLink.display_order"
    )
    revisions: Mapped[List["CardRevision"]] = relationship(
        back_populates="card", cascade="all, delete-orphan", order_by="CardRevision.version.desc()"
    )
    qr_codes: Mapped[List["QRCode"]] = relationship(back_populates="card")
    leads: Mapped[List["ContactLead"]] = relationship(
        back_populates="card", cascade="all, delete-orphan"
    )


class CardSocialLink(Base):
    """Social and custom links belonging to a business card."""

    __tablename__ = "card_social_links"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    card_id: Mapped[int] = mapped_column(
        ForeignKey("business_cards.id", ondelete="CASCADE"), nullable=False, index=True
    )
    platform: Mapped[str] = mapped_column(String(50), nullable=False)
    label: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    url: Mapped[str] = mapped_column(String(500), nullable=False)
    display_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    card: Mapped["BusinessCard"] = relationship(back_populates="social_links")


class CardRevision(Base):
    """Version snapshot history whenever a business card is updated."""

    __tablename__ = "card_revisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    card_id: Mapped[int] = mapped_column(
        ForeignKey("business_cards.id", ondelete="CASCADE"), nullable=False, index=True
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    snapshot_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    change_note: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    card: Mapped["BusinessCard"] = relationship(back_populates="revisions")


class QRCode(Base):
    """Static and Dynamic QR codes with visual customization and expiration."""

    __tablename__ = "qr_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    card_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("business_cards.id", ondelete="SET NULL"), nullable=True, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(64), default="General", nullable=False)
    # qr_type: business_card | vcard | url | email | phone | whatsapp | wifi | location | social | text
    qr_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    is_dynamic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)

    # Actual payload or target URL for dynamic redirect
    payload_content: Mapped[str] = mapped_column(Text, nullable=False)
    destination_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    # Visual Customization
    fg_color: Mapped[str] = mapped_column(String(32), default="#111827", nullable=False)
    bg_color: Mapped[str] = mapped_column(String(32), default="#FFFFFF", nullable=False)
    pattern_style: Mapped[str] = mapped_column(String(32), default="square", nullable=False)
    frame_style: Mapped[str] = mapped_column(String(32), default="none", nullable=False)
    frame_label: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    error_correction: Mapped[str] = mapped_column(String(8), default="M", nullable=False)
    logo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    # Status & Access
    # status: active | paused | disabled | expired
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False, index=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    access_password_hash: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    scan_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    owner: Mapped["User"] = relationship(back_populates="qr_codes")
    card: Mapped[Optional["BusinessCard"]] = relationship(back_populates="qr_codes")
    scan_events: Mapped[List["QRScanEvent"]] = relationship(
        back_populates="qr_code", cascade="all, delete-orphan"
    )
    destination_history: Mapped[List["QRDestinationHistory"]] = relationship(
        back_populates="qr_code", cascade="all, delete-orphan", order_by="QRDestinationHistory.changed_at.desc()"
    )
    campaign_links: Mapped[List["CampaignQRCode"]] = relationship(
        back_populates="qr_code", cascade="all, delete-orphan"
    )


class QRDestinationHistory(Base):
    """Audit trail of destination changes on dynamic QR codes."""

    __tablename__ = "qr_destination_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    qr_code_id: Mapped[int] = mapped_column(
        ForeignKey("qr_codes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    previous_destination: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    new_destination: Mapped[str] = mapped_column(String(1000), nullable=False)
    changed_by_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    qr_code: Mapped["QRCode"] = relationship(back_populates="destination_history")


class QRScanEvent(Base):
    """Recorded scan events for dynamic QR codes with privacy-conscious visitor estimates."""

    __tablename__ = "qr_scan_events"
    __table_args__ = (
        Index("ix_qr_scan_qr_time", "qr_code_id", "scanned_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    qr_code_id: Mapped[int] = mapped_column(
        ForeignKey("qr_codes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scanned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)

    # Privacy-preserving visitor fingerprint hash (salted daily/app hash of IP+UA, never raw PII)
    visitor_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    user_agent: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    device_type: Mapped[str] = mapped_column(String(32), default="Unknown", nullable=False)  # Mobile, Desktop, Tablet, Bot
    os_name: Mapped[str] = mapped_column(String(32), default="Unknown", nullable=False)  # Android, iOS, Windows, macOS, Linux, Other
    browser_name: Mapped[str] = mapped_column(String(32), default="Unknown", nullable=False)
    is_likely_bot: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # Approximate IP-derived geo (when available; never exact GPS)
    country: Mapped[str] = mapped_column(String(64), default="Unknown", nullable=False)
    region: Mapped[str] = mapped_column(String(64), default="Unknown", nullable=False)
    city: Mapped[str] = mapped_column(String(64), default="Unknown", nullable=False)
    referer: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    qr_code: Mapped["QRCode"] = relationship(back_populates="scan_events")


class Campaign(Base):
    """Marketing or event campaigns grouping multiple QR codes."""

    __tablename__ = "campaigns"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    category: Mapped[str] = mapped_column(String(64), default="Business networking", nullable=False)
    # status: active | paused | completed
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False, index=True)
    start_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    end_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    owner: Mapped["User"] = relationship(back_populates="campaigns")
    qr_links: Mapped[List["CampaignQRCode"]] = relationship(
        back_populates="campaign", cascade="all, delete-orphan"
    )


class CampaignQRCode(Base):
    """Join table linking campaigns and QR codes."""

    __tablename__ = "campaign_qr_codes"
    __table_args__ = (
        UniqueConstraint("campaign_id", "qr_code_id", name="uq_campaign_qr"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    campaign_id: Mapped[int] = mapped_column(
        ForeignKey("campaigns.id", ondelete="CASCADE"), nullable=False
    )
    qr_code_id: Mapped[int] = mapped_column(
        ForeignKey("qr_codes.id", ondelete="CASCADE"), nullable=False
    )
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    campaign: Mapped["Campaign"] = relationship(back_populates="qr_links")
    qr_code: Mapped["QRCode"] = relationship(back_populates="campaign_links")


class ContactLead(Base):
    """Visitor enquiries submitted through a public digital business card."""

    __tablename__ = "contact_leads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    card_id: Mapped[int] = mapped_column(
        ForeignKey("business_cards.id", ondelete="CASCADE"), nullable=False, index=True
    )
    owner_user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    visitor_name: Mapped[str] = mapped_column(String(120), nullable=False)
    visitor_email: Mapped[str] = mapped_column(String(255), nullable=False)
    visitor_phone: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    visitor_company: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    consent_given: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    # status: new | read | contacted | archived
    status: Mapped[str] = mapped_column(String(32), default="new", nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    card: Mapped["BusinessCard"] = relationship(back_populates="leads")


class Subscription(Base):
    """User subscription tier (free or premium) controlling plan limits."""

    __tablename__ = "subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    plan_name: Mapped[str] = mapped_column(String(32), default="free", nullable=False)  # free | premium
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False)
    max_cards: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    max_dynamic_qrs: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(back_populates="subscription")


class Notification(Base):
    """In-app notification center entries for users."""

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(32), default="info", nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class AuditLog(Base):
    """Security and administrative audit log."""

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    actor_user_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    action: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(50), nullable=False)
    resource_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)


class RefreshToken(Base):
    """Stored refresh token metadata for rotation and revocation."""

    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    jti: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class EmailVerification(Base):
    """Time-limited OTP verification codes for email verification."""

    __tablename__ = "email_verifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    otp_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class PasswordResetToken(Base):
    """Time-limited password reset tokens."""

    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
