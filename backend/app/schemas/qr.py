"""Pydantic schemas for QR code generation, management, bulk creation, and history."""

from datetime import datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, Field


SUPPORTED_QR_TYPES = (
    "business_card",
    "vcard",
    "url",
    "email",
    "phone",
    "whatsapp",
    "wifi",
    "location",
    "social",
    "text",
)


class QRCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    category: str = Field(default="General", max_length=64)
    qr_type: str = Field(
        ...,
        pattern="^(business_card|vcard|url|email|phone|whatsapp|wifi|location|social|text)$",
    )
    is_dynamic: bool = True
    card_id: Optional[int] = None
    destination_url: Optional[str] = Field(default=None, max_length=1000)
    structured_data: Dict[str, str] = Field(default_factory=dict)

    fg_color: str = "#111827"
    bg_color: str = "#FFFFFF"
    pattern_style: str = Field(default="square", pattern="^(square|rounded|dots)$")
    frame_style: str = Field(default="none", pattern="^(none|badge|banner)$")
    frame_label: Optional[str] = Field(default="SCAN ME", max_length=40)
    error_correction: str = Field(default="M", pattern="^(L|M|Q|H)$")
    expires_at: Optional[datetime] = None
    access_password: Optional[str] = Field(default=None, max_length=100)


class QRUpdateRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    category: Optional[str] = Field(default=None, max_length=64)
    card_id: Optional[int] = None
    destination_url: Optional[str] = Field(default=None, max_length=1000)
    fg_color: Optional[str] = None
    bg_color: Optional[str] = None
    pattern_style: Optional[str] = Field(default=None, pattern="^(square|rounded|dots)$")
    frame_style: Optional[str] = Field(default=None, pattern="^(none|badge|banner)$")
    frame_label: Optional[str] = Field(default=None, max_length=40)
    error_correction: Optional[str] = Field(default=None, pattern="^(L|M|Q|H)$")
    expires_at: Optional[datetime] = None
    clear_expiration: bool = False
    access_password: Optional[str] = Field(default=None, max_length=100)
    clear_access_password: bool = False


class QRDestinationHistoryOut(BaseModel):
    id: int
    previous_destination: Optional[str]
    new_destination: str
    changed_at: datetime

    model_config = {"from_attributes": True}


class QRCodeOut(BaseModel):
    id: int
    user_id: int
    card_id: Optional[int]
    name: str
    category: str
    qr_type: str
    is_dynamic: bool
    slug: str
    payload_content: str
    destination_url: Optional[str]
    encoded_value: str = ""
    fg_color: str
    bg_color: str
    pattern_style: str
    frame_style: str
    frame_label: Optional[str]
    error_correction: str
    logo_url: Optional[str]
    status: str
    expires_at: Optional[datetime]
    has_password: bool = False
    scan_count: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BulkQRItem(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    destination_url: str = Field(..., max_length=1000)
    category: str = "Bulk"


class BulkQRCreateRequest(BaseModel):
    items: List[BulkQRItem] = Field(..., min_length=1, max_length=50)
    is_dynamic: bool = True
    fg_color: str = "#111827"
    bg_color: str = "#FFFFFF"
