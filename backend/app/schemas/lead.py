"""Pydantic schemas for public visitor enquiries and lead management."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class LeadCreateRequest(BaseModel):
    visitor_name: str = Field(..., min_length=2, max_length=120)
    visitor_email: EmailStr
    visitor_phone: Optional[str] = Field(default=None, max_length=30)
    visitor_company: Optional[str] = Field(default=None, max_length=120)
    message: str = Field(..., min_length=3, max_length=3000)
    consent_given: bool = True


class LeadUpdateRequest(BaseModel):
    status: str = Field(..., pattern="^(new|read|contacted|archived)$")


class LeadOut(BaseModel):
    id: int
    card_id: int
    visitor_name: str
    visitor_email: EmailStr
    visitor_phone: Optional[str]
    visitor_company: Optional[str]
    message: str
    consent_given: bool
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}
