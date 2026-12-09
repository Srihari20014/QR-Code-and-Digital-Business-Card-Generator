"""Pydantic schemas for QR marketing campaigns."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


class CampaignCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    category: str = Field(default="Business networking", max_length=64)
    status: str = Field(default="active", pattern="^(active|paused|completed)$")
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    qr_code_ids: List[int] = Field(default_factory=list)


class CampaignUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    category: Optional[str] = Field(default=None, max_length=64)
    status: Optional[str] = Field(default=None, pattern="^(active|paused|completed)$")
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    qr_code_ids: Optional[List[int]] = None


class CampaignOut(BaseModel):
    id: int
    user_id: int
    name: str
    description: Optional[str]
    category: str
    status: str
    start_date: Optional[datetime]
    end_date: Optional[datetime]
    qr_code_ids: List[int] = Field(default_factory=list)
    total_scans: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
