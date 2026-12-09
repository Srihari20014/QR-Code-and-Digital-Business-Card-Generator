"""Pydantic schemas for authentication, user profiles, MFA, and account settings."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class RegisterRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=120)
    email: EmailStr
    mobile_number: Optional[str] = Field(default=None, max_length=30)
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)


class RegisterResponse(BaseModel):
    message: str
    email: EmailStr
    verification_required: bool = True
    dev_otp: Optional[str] = None


class VerifyEmailRequest(BaseModel):
    email: EmailStr
    otp: str = Field(..., min_length=6, max_length=6)


class ResendOTPRequest(BaseModel):
    email: EmailStr


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)
    remember_me: bool = False
    mfa_code: Optional[str] = Field(default=None, max_length=10)


class UserSummary(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    mobile_number: Optional[str] = None
    role: str
    status: str
    is_email_verified: bool
    mfa_enabled: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    mfa_required: bool = False
    user: Optional[UserSummary] = None


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = None
    revoke_all: bool = False


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class ForgotPasswordResponse(BaseModel):
    message: str
    dev_reset_token: Optional[str] = None


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=10, max_length=255)
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)


class UserProfileSchema(BaseModel):
    avatar_url: Optional[str] = None
    job_title: Optional[str] = None
    company_name: Optional[str] = None
    organization_name: Optional[str] = None
    bio: Optional[str] = None
    website: Optional[str] = None
    location: Optional[str] = None
    timezone_name: str = "UTC"

    model_config = {"from_attributes": True}


class SubscriptionSchema(BaseModel):
    plan_name: str
    status: str
    max_cards: int
    max_dynamic_qrs: int
    started_at: datetime
    expires_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class UserMeResponse(BaseModel):
    user: UserSummary
    profile: Optional[UserProfileSchema] = None
    subscription: Optional[SubscriptionSchema] = None


class UpdateMeRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    mobile_number: Optional[str] = Field(default=None, max_length=30)
    job_title: Optional[str] = Field(default=None, max_length=120)
    company_name: Optional[str] = Field(default=None, max_length=120)
    organization_name: Optional[str] = Field(default=None, max_length=120)
    bio: Optional[str] = Field(default=None, max_length=2000)
    website: Optional[str] = Field(default=None, max_length=255)
    location: Optional[str] = Field(default=None, max_length=120)
    timezone_name: Optional[str] = Field(default=None, max_length=64)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8, max_length=128)
    confirm_password: str = Field(..., min_length=8, max_length=128)


class MFASetupResponse(BaseModel):
    secret: str
    otpauth_uri: str


class MFAVerifyRequest(BaseModel):
    code: str = Field(..., min_length=6, max_length=10)


class NotificationSchema(BaseModel):
    id: int
    title: str
    message: str
    category: str
    is_read: bool
    created_at: datetime

    model_config = {"from_attributes": True}
