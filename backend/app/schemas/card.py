"""Pydantic schemas for digital business cards, templates, social links, and revisions."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class SocialLinkItem(BaseModel):
    platform: str = Field(..., min_length=1, max_length=50)
    label: Optional[str] = Field(default=None, max_length=80)
    url: str = Field(..., min_length=3, max_length=500)
    display_order: int = 0


class SocialLinkOut(SocialLinkItem):
    id: int

    model_config = {"from_attributes": True}


class CardTemplateOut(BaseModel):
    id: int
    name: str
    category: str
    description: str
    theme_mode: str
    background_color: str
    accent_color: str
    text_color: str
    button_color: str
    font_family: str
    layout_style: str
    is_premium: bool

    model_config = {"from_attributes": True}


class BusinessCardCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=120)
    template_id: Optional[int] = None
    full_name: str = Field(..., min_length=2, max_length=120)
    designation: Optional[str] = Field(default=None, max_length=120)
    bio: Optional[str] = Field(default=None, max_length=3000)
    company: Optional[str] = Field(default=None, max_length=120)
    profile_photo_url: Optional[str] = Field(default=None, max_length=500)
    company_logo_url: Optional[str] = Field(default=None, max_length=500)

    mobile_number: Optional[str] = Field(default=None, max_length=30)
    whatsapp_number: Optional[str] = Field(default=None, max_length=30)
    email: Optional[str] = Field(default=None, max_length=255)
    office_phone: Optional[str] = Field(default=None, max_length=30)
    office_address: Optional[str] = Field(default=None, max_length=255)
    website: Optional[str] = Field(default=None, max_length=255)
    portfolio_url: Optional[str] = Field(default=None, max_length=255)

    theme_mode: str = Field(default="light", pattern="^(light|dark)$")
    background_color: str = "#FFFFFF"
    accent_color: str = "#2563EB"
    text_color: str = "#111827"
    button_color: str = "#2563EB"
    font_family: str = Field(default="Inter", max_length=64)
    layout_style: str = Field(default="centered", max_length=32)
    photo_position: str = Field(default="top-center", max_length=32)
    logo_position: str = Field(default="top-right", max_length=32)

    status: str = Field(default="draft", pattern="^(draft|published|inactive)$")
    visibility: str = Field(default="public", pattern="^(public|private|unlisted)$")
    hide_phone: bool = False
    hide_email: bool = False
    hide_address: bool = False
    allow_enquiries: bool = True
    access_password: Optional[str] = Field(default=None, max_length=100)
    social_links: List[SocialLinkItem] = Field(default_factory=list)


class BusinessCardUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=120)
    template_id: Optional[int] = None
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    designation: Optional[str] = Field(default=None, max_length=120)
    bio: Optional[str] = Field(default=None, max_length=3000)
    company: Optional[str] = Field(default=None, max_length=120)
    profile_photo_url: Optional[str] = Field(default=None, max_length=500)
    company_logo_url: Optional[str] = Field(default=None, max_length=500)

    mobile_number: Optional[str] = Field(default=None, max_length=30)
    whatsapp_number: Optional[str] = Field(default=None, max_length=30)
    email: Optional[str] = Field(default=None, max_length=255)
    office_phone: Optional[str] = Field(default=None, max_length=30)
    office_address: Optional[str] = Field(default=None, max_length=255)
    website: Optional[str] = Field(default=None, max_length=255)
    portfolio_url: Optional[str] = Field(default=None, max_length=255)

    theme_mode: Optional[str] = Field(default=None, pattern="^(light|dark)$")
    background_color: Optional[str] = None
    accent_color: Optional[str] = None
    text_color: Optional[str] = None
    button_color: Optional[str] = None
    font_family: Optional[str] = Field(default=None, max_length=64)
    layout_style: Optional[str] = Field(default=None, max_length=32)
    photo_position: Optional[str] = Field(default=None, max_length=32)
    logo_position: Optional[str] = Field(default=None, max_length=32)

    status: Optional[str] = Field(default=None, pattern="^(draft|published|inactive)$")
    visibility: Optional[str] = Field(default=None, pattern="^(public|private|unlisted)$")
    hide_phone: Optional[bool] = None
    hide_email: Optional[bool] = None
    hide_address: Optional[bool] = None
    allow_enquiries: Optional[bool] = None
    access_password: Optional[str] = Field(default=None, max_length=100)
    clear_access_password: bool = False
    social_links: Optional[List[SocialLinkItem]] = None
    change_note: Optional[str] = Field(default=None, max_length=255)


class BusinessCardOut(BaseModel):
    id: int
    user_id: int
    template_id: Optional[int]
    slug: str
    title: str
    full_name: str
    designation: Optional[str]
    bio: Optional[str]
    company: Optional[str]
    profile_photo_url: Optional[str]
    company_logo_url: Optional[str]

    mobile_number: Optional[str]
    whatsapp_number: Optional[str]
    email: Optional[str]
    office_phone: Optional[str]
    office_address: Optional[str]
    website: Optional[str]
    portfolio_url: Optional[str]

    theme_mode: str
    background_color: str
    accent_color: str
    text_color: str
    button_color: str
    font_family: str
    layout_style: str
    photo_position: str
    logo_position: str

    status: str
    visibility: str
    hide_phone: bool
    hide_email: bool
    hide_address: bool
    allow_enquiries: bool
    has_password: bool = False
    is_reported: bool
    view_count: int
    version: int
    created_at: datetime
    updated_at: datetime
    social_links: List[SocialLinkOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class CardRevisionOut(BaseModel):
    id: int
    card_id: int
    version: int
    snapshot_json: dict
    change_note: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class PublicBusinessCardOut(BaseModel):
    slug: str
    title: str
    full_name: str
    designation: Optional[str]
    bio: Optional[str]
    company: Optional[str]
    profile_photo_url: Optional[str]
    company_logo_url: Optional[str]
    mobile_number: Optional[str] = None
    whatsapp_number: Optional[str] = None
    email: Optional[str] = None
    office_phone: Optional[str] = None
    office_address: Optional[str] = None
    website: Optional[str] = None
    portfolio_url: Optional[str] = None
    theme_mode: str
    background_color: str
    accent_color: str
    text_color: str
    button_color: str
    font_family: str
    layout_style: str
    photo_position: str
    logo_position: str
    allow_enquiries: bool
    password_protected: bool = False
    social_links: List[SocialLinkOut] = Field(default_factory=list)
