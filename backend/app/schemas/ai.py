"""Pydantic schemas for optional AI assistant endpoints."""

from typing import Optional
from pydantic import BaseModel, Field


class AIBioRequest(BaseModel):
    full_name: str
    role: str
    company: Optional[str] = None
    skills_or_focus: Optional[str] = None
    tone: str = "professional"


class AIImproveTextRequest(BaseModel):
    text: str = Field(..., min_length=5, max_length=3000)
    goal: str = "clarity and professionalism"


class AIDesignRequest(BaseModel):
    industry: str
    role: str
    vibe: str = "modern"


class AIResponse(BaseModel):
    ai_configured: bool
    provider: str
    result: str
