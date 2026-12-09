"""Pydantic schemas for Admin and Super Admin portal."""

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, EmailStr, Field


class AdminUserStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(active|inactive|suspended)$")
    reason: Optional[str] = Field(default=None, max_length=255)


class AdminUserRoleUpdate(BaseModel):
    role: str = Field(..., pattern="^(user|admin|super_admin)$")


class AdminUserSubscriptionUpdate(BaseModel):
    plan_name: str = Field(..., pattern="^(free|premium)$")


class CreateAdminRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field(default="admin", pattern="^(admin|super_admin)$")


class AdminCardModerationRequest(BaseModel):
    action: str = Field(..., pattern="^(unpublish|publish|clear_report|remove)$")
    reason: Optional[str] = Field(default=None, max_length=255)


class AdminQRStatusRequest(BaseModel):
    status: str = Field(..., pattern="^(active|paused|disabled)$")
    reason: Optional[str] = Field(default=None, max_length=255)


class AuditLogOut(BaseModel):
    id: int
    actor_user_id: Optional[int]
    action: str
    resource_type: str
    resource_id: Optional[str]
    details: Optional[str]
    ip_address: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}


class AdminDashboardOut(BaseModel):
    total_users: int
    active_users: int
    suspended_users: int
    new_registrations_7d: int
    total_cards: int
    published_cards: int
    reported_cards: int
    total_qrs: int
    active_qrs: int
    total_scan_requests: int
    recent_audit_logs: List[AuditLogOut]


class PlatformTrendPoint(BaseModel):
    date: str
    registrations: int
    cards_created: int
    qrs_created: int
    scans: int


class PopularTemplateItem(BaseModel):
    template_name: str
    card_count: int


class PlatformCampaignItem(BaseModel):
    campaign_name: str
    category: str
    total_scans: int


class AdminPlatformAnalyticsOut(BaseModel):
    daily_active_users: int
    monthly_active_users: int
    trends: List[PlatformTrendPoint]
    popular_templates: List[PopularTemplateItem]
    top_campaigns: List[PlatformCampaignItem]
