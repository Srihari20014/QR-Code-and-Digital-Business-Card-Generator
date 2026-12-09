"""Authentication, registration, MFA, token rotation, and audit logging service."""

from datetime import datetime, timedelta, timezone
import secrets
from typing import Optional

from fastapi import HTTPException, status
import jwt
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_refresh_token,
    generate_otp,
    generate_totp_secret,
    get_totp_uri,
    hash_password,
    hash_token,
    validate_password_strength,
    verify_password,
    verify_totp_code,
)
from app.models.models import (
    AuditLog,
    EmailVerification,
    Notification,
    PasswordResetToken,
    RefreshToken,
    Subscription,
    User,
    UserProfile,
)
from app.schemas.auth import (
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    TokenResponse,
    UserSummary,
)
from app.services.email_service import send_email

MAX_FAILED_ATTEMPTS = 5
LOCKOUT_MINUTES = 15


def log_audit(
    db: Session,
    actor_user_id: Optional[int],
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    details: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> None:
    """Append an immutable audit log entry."""
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        details=details,
        ip_address=ip_address,
    )
    db.add(entry)


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def register_user(db: Session, payload: RegisterRequest, ip: str) -> tuple[User, Optional[str]]:
    """Create a new registered user, profile, free subscription, and email OTP."""
    if payload.password != payload.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Password and confirmation password do not match.",
        )

    strength_error = validate_password_strength(payload.password)
    if strength_error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=strength_error)

    email_norm = payload.email.strip().lower()
    existing = db.query(User).filter(User.email == email_norm).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    user = User(
        full_name=payload.full_name.strip(),
        email=email_norm,
        mobile_number=payload.mobile_number.strip() if payload.mobile_number else None,
        password_hash=hash_password(payload.password),
        role="user",
        status="active",
        is_email_verified=False,
    )
    db.add(user)
    db.flush()

    db.add(UserProfile(user_id=user.id))
    db.add(Subscription(user_id=user.id, plan_name="free", max_cards=5, max_dynamic_qrs=10))
    db.add(
        Notification(
            user_id=user.id,
            title="Welcome to QR Card Studio!",
            message="Verify your email and create your first digital business card or dynamic QR code.",
            category="welcome",
        )
    )

    otp = generate_otp(6)
    db.add(
        EmailVerification(
            user_id=user.id,
            otp_hash=hash_token(otp),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
        )
    )
    log_audit(db, user.id, "user_registered", "user", str(user.id), f"email={email_norm}", ip)
    db.commit()
    db.refresh(user)

    sent = send_email(
        email_norm,
        "Verify your email - QR Code and Digital Business Card Generator",
        f"Hello {user.full_name},\n\nYour email verification code is: {otp}\nIt expires in 15 minutes.\n",
    )
    settings = get_settings()
    dev_otp = otp if (settings.DEBUG and not sent) else None
    return user, dev_otp


def verify_email_otp(db: Session, email: str, otp: str, ip: str) -> None:
    """Verify a user's email address using a 6-digit OTP."""
    user = db.query(User).filter(User.email == email.strip().lower()).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found.")
    if user.is_email_verified:
        return

    record = (
        db.query(EmailVerification)
        .filter(EmailVerification.user_id == user.id, EmailVerification.used.is_(False))
        .order_by(EmailVerification.created_at.desc())
        .first()
    )
    now = datetime.now(timezone.utc)
    if not record or _as_utc(record.expires_at) < now or record.otp_hash != hash_token(otp.strip()):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification code.",
        )

    record.used = True
    user.is_email_verified = True
    log_audit(db, user.id, "email_verified", "user", str(user.id), None, ip)
    db.commit()


def resend_verification_otp(db: Session, email: str) -> Optional[str]:
    """Issue a fresh email verification OTP."""
    user = db.query(User).filter(User.email == email.strip().lower()).first()
    if not user or user.is_email_verified:
        return None
    otp = generate_otp(6)
    db.add(
        EmailVerification(
            user_id=user.id,
            otp_hash=hash_token(otp),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=15),
        )
    )
    db.commit()
    sent = send_email(
        user.email,
        "New verification code - QR Code and Digital Business Card Generator",
        f"Your new verification code is: {otp}\nIt expires in 15 minutes.\n",
    )
    settings = get_settings()
    return otp if (settings.DEBUG and not sent) else None


def login_user(db: Session, payload: LoginRequest, ip: str) -> TokenResponse:
    """Authenticate credentials, check lockout/status/MFA, and issue JWT pair."""
    email_norm = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email_norm).first()
    now = datetime.now(timezone.utc)

    if not user:
        log_audit(db, None, "login_failed", "auth", None, f"unknown email={email_norm}", ip)
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    if user.locked_until and _as_utc(user.locked_until) > now:
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Account temporarily locked due to multiple failed login attempts. Try again later.",
        )

    if not verify_password(payload.password, user.password_hash):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= MAX_FAILED_ATTEMPTS:
            user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
        log_audit(db, user.id, "login_failed", "auth", str(user.id), "bad password", ip)
        db.commit()
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

    if user.status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Account is {user.status}. Contact an administrator.",
        )

    if not user.is_email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email address is not verified yet. Please verify using your OTP.",
        )

    if user.mfa_enabled:
        if not payload.mfa_code:
            return TokenResponse(mfa_required=True)
        if not verify_totp_code(user.mfa_secret or "", payload.mfa_code):
            log_audit(db, user.id, "mfa_failed", "auth", str(user.id), None, ip)
            db.commit()
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid MFA code.")

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now

    access_token = create_access_token(str(user.id), user.role)
    jti = secrets.token_hex(16)
    refresh_token, exp = create_refresh_token(str(user.id), jti, remember_me=payload.remember_me)
    db.add(
        RefreshToken(
            user_id=user.id,
            jti=jti,
            token_hash=hash_token(refresh_token),
            expires_at=exp,
        )
    )
    action = "admin_login" if user.role in {"admin", "super_admin"} else "user_login"
    log_audit(db, user.id, action, "auth", str(user.id), f"role={user.role}", ip)
    db.commit()
    db.refresh(user)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        mfa_required=False,
        user=UserSummary.model_validate(user),
    )


def rotate_refresh_token(db: Session, raw_refresh_token: str, ip: str) -> TokenResponse:
    """Validate and rotate a refresh token, revoking the old token record."""
    try:
        payload = decode_refresh_token(raw_refresh_token)
        user_id = int(payload["sub"])
        jti = payload["jti"]
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid refresh token.")

    stored = db.query(RefreshToken).filter(RefreshToken.jti == jti).first()
    now = datetime.now(timezone.utc)
    if (
        not stored
        or stored.revoked
        or _as_utc(stored.expires_at) < now
        or stored.token_hash != hash_token(raw_refresh_token)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired or been revoked.",
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user or user.status != "active":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User is not active.")

    # Revoke old token and issue rotated pair
    stored.revoked = True
    new_jti = secrets.token_hex(16)
    new_access = create_access_token(str(user.id), user.role)
    new_refresh, exp = create_refresh_token(str(user.id), new_jti)
    db.add(
        RefreshToken(
            user_id=user.id,
            jti=new_jti,
            token_hash=hash_token(new_refresh),
            expires_at=exp,
        )
    )
    log_audit(db, user.id, "token_refreshed", "auth", str(user.id), None, ip)
    db.commit()

    return TokenResponse(
        access_token=new_access,
        refresh_token=new_refresh,
        user=UserSummary.model_validate(user),
    )


def logout_user(db: Session, user: User, refresh_token: Optional[str], revoke_all: bool, ip: str) -> None:
    """Revoke one refresh token or all refresh tokens for the user."""
    if revoke_all:
        db.query(RefreshToken).filter(
            RefreshToken.user_id == user.id, RefreshToken.revoked.is_(False)
        ).update({"revoked": True})
    elif refresh_token:
        try:
            payload = decode_refresh_token(refresh_token)
            jti = payload.get("jti")
            if jti:
                db.query(RefreshToken).filter(
                    RefreshToken.jti == jti, RefreshToken.user_id == user.id
                ).update({"revoked": True})
        except jwt.PyJWTError:
            pass
    log_audit(db, user.id, "user_logout", "auth", str(user.id), f"revoke_all={revoke_all}", ip)
    db.commit()


def create_password_reset(db: Session, email: str, ip: str) -> Optional[str]:
    """Create a time-limited password reset token without leaking whether email exists."""
    user = db.query(User).filter(User.email == email.strip().lower()).first()
    if not user:
        return None
    raw_token = secrets.token_urlsafe(32)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
        )
    )
    log_audit(db, user.id, "password_reset_requested", "auth", str(user.id), None, ip)
    db.commit()

    sent = send_email(
        user.email,
        "Password reset - QR Code and Digital Business Card Generator",
        f"Use this token to reset your password (valid 30 minutes):\n\n{raw_token}\n",
    )
    settings = get_settings()
    return raw_token if (settings.DEBUG and not sent) else None


def reset_password_with_token(db: Session, payload: ResetPasswordRequest, ip: str) -> None:
    """Validate reset token, update password hash, and revoke active sessions."""
    if payload.new_password != payload.confirm_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Passwords do not match.")
    strength_err = validate_password_strength(payload.new_password)
    if strength_err:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=strength_err)

    token_rec = (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.token_hash == hash_token(payload.token.strip()),
            PasswordResetToken.used.is_(False),
        )
        .first()
    )
    now = datetime.now(timezone.utc)
    if not token_rec or _as_utc(token_rec.expires_at) < now:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token.")

    user = db.query(User).filter(User.id == token_rec.user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    token_rec.used = True
    user.password_hash = hash_password(payload.new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    db.query(RefreshToken).filter(RefreshToken.user_id == user.id).update({"revoked": True})
    log_audit(db, user.id, "password_reset_completed", "auth", str(user.id), None, ip)
    db.commit()


def begin_mfa_setup(db: Session, user: User) -> tuple[str, str]:
    """Generate and store a pending TOTP secret for the user."""
    secret = generate_totp_secret()
    user.mfa_secret = secret
    db.commit()
    return secret, get_totp_uri(secret, user.email)


def confirm_mfa_setup(db: Session, user: User, code: str, ip: str) -> None:
    """Enable MFA once the user verifies a valid TOTP code."""
    if not user.mfa_secret or not verify_totp_code(user.mfa_secret, code):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid authenticator code.")
    user.mfa_enabled = True
    log_audit(db, user.id, "mfa_enabled", "auth", str(user.id), None, ip)
    db.commit()


def disable_mfa(db: Session, user: User, code: str, ip: str) -> None:
    """Disable MFA after verifying a valid TOTP code."""
    if not user.mfa_enabled:
        return
    if not verify_totp_code(user.mfa_secret or "", code):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid authenticator code.")
    user.mfa_enabled = False
    user.mfa_secret = None
    log_audit(db, user.id, "mfa_disabled", "auth", str(user.id), None, ip)
    db.commit()
