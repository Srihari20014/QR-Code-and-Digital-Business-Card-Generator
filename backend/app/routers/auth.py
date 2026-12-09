"""Authentication endpoints: register, verify email, login, refresh, logout, password recovery."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.rate_limit import client_ip, rate_limiter
from app.database.session import get_db
from app.models.models import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    ForgotPasswordResponse,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    RegisterResponse,
    ResendOTPRequest,
    ResetPasswordRequest,
    TokenResponse,
    VerifyEmailRequest,
)
from app.services import auth_service

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    rate_limiter.check(ip, "register", max_requests=10, window_seconds=60)
    user, dev_otp = auth_service.register_user(db, payload, ip)
    return RegisterResponse(
        message="Registration successful. Please verify your email with the 6-digit OTP.",
        email=user.email,
        dev_otp=dev_otp,
    )


@router.post("/verify-email")
def verify_email(payload: VerifyEmailRequest, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    rate_limiter.check(ip, "verify_email", max_requests=15, window_seconds=60)
    auth_service.verify_email_otp(db, payload.email, payload.otp, ip)
    return {"message": "Email verified successfully. You can now sign in."}


@router.post("/resend-otp")
def resend_otp(payload: ResendOTPRequest, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    rate_limiter.check(ip, "resend_otp", max_requests=5, window_seconds=60)
    dev_otp = auth_service.resend_verification_otp(db, payload.email)
    return {"message": "If an unverified account exists, a new OTP has been sent.", "dev_otp": dev_otp}


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    rate_limiter.check(ip, "login", max_requests=15, window_seconds=60)
    return auth_service.login_user(db, payload, ip)


@router.post("/refresh", response_model=TokenResponse)
def refresh(payload: RefreshRequest, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    return auth_service.rotate_refresh_token(db, payload.refresh_token, ip)


@router.post("/logout")
def logout(
    payload: LogoutRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    auth_service.logout_user(db, current_user, payload.refresh_token, payload.revoke_all, client_ip(request))
    return {"message": "Logged out successfully."}


@router.post("/forgot-password", response_model=ForgotPasswordResponse)
def forgot_password(payload: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    rate_limiter.check(ip, "forgot_password", max_requests=5, window_seconds=60)
    dev_token = auth_service.create_password_reset(db, payload.email, ip)
    return ForgotPasswordResponse(
        message="If that email is registered, a password reset token has been sent.",
        dev_reset_token=dev_token,
    )


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    ip = client_ip(request)
    auth_service.reset_password_with_token(db, payload, ip)
    return {"message": "Password reset successfully. Please sign in with your new password."}
