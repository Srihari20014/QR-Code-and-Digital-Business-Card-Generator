"""Security utilities: Argon2 password hashing, JWT tokens, OTP/TOTP, and URL safety."""

from datetime import datetime, timedelta, timezone
import hashlib
import re
import secrets
from typing import Any, Dict, Optional
from urllib.parse import urlparse

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
import jwt
import pyotp

from app.core.config import get_settings

_ph = PasswordHasher()


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2 hash."""
    try:
        return _ph.verify(password_hash, password)
    except VerifyMismatchError:
        return False
    except Exception:
        return False


def validate_password_strength(password: str) -> Optional[str]:
    """Return an error message if the password does not meet strength rules."""
    if len(password) < 8:
        return "Password must be at least 8 characters long."
    if not re.search(r"[A-Z]", password):
        return "Password must contain at least one uppercase letter."
    if not re.search(r"[a-z]", password):
        return "Password must contain at least one lowercase letter."
    if not re.search(r"\d", password):
        return "Password must contain at least one number."
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>_\-+=/\\\[\];'`~]", password):
        return "Password must contain at least one special character."
    return None


def create_access_token(subject: str, role: str, extra: Optional[Dict[str, Any]] = None) -> str:
    """Issue a short-lived JWT access token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    payload: Dict[str, Any] = {
        "sub": subject,
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    }
    if extra:
        payload.update(extra)
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(subject: str, jti: str, remember_me: bool = False) -> tuple[str, datetime]:
    """Issue a JWT refresh token along with its expiration timestamp."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    days = settings.REMEMBER_ME_REFRESH_DAYS if remember_me else settings.REFRESH_TOKEN_EXPIRE_DAYS
    exp = now + timedelta(days=days)
    payload = {
        "sub": subject,
        "jti": jti,
        "type": "refresh",
        "iat": now,
        "exp": exp,
    }
    token = jwt.encode(payload, settings.JWT_REFRESH_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, exp


def decode_access_token(token: str) -> Dict[str, Any]:
    """Decode and validate an access JWT."""
    settings = get_settings()
    payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Invalid token type")
    return payload


def decode_refresh_token(token: str) -> Dict[str, Any]:
    """Decode and validate a refresh JWT."""
    settings = get_settings()
    payload = jwt.decode(token, settings.JWT_REFRESH_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
    if payload.get("type") != "refresh":
        raise jwt.InvalidTokenError("Invalid token type")
    return payload


def hash_token(raw_token: str) -> str:
    """Return SHA-256 hex digest of a token or OTP for safe DB storage."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_otp(length: int = 6) -> str:
    """Generate a cryptographically random numeric OTP."""
    return "".join(str(secrets.randbelow(10)) for _ in range(length))


def generate_slug(nbytes: int = 9) -> str:
    """Generate an unpredictable URL-safe slug for cards and dynamic QR codes."""
    return secrets.token_urlsafe(nbytes)


def generate_totp_secret() -> str:
    """Generate a base32 TOTP secret for 2FA."""
    return pyotp.random_base32()


def verify_totp_code(secret: str, code: str) -> bool:
    """Verify a 6-digit TOTP code with +/- 1 step clock tolerance."""
    if not secret or not code:
        return False
    totp = pyotp.TOTP(secret)
    return bool(totp.verify(code.strip(), valid_window=1))


def get_totp_uri(secret: str, email: str, issuer: str = "QR Card Studio") -> str:
    """Return otpauth:// provisioning URI for authenticator apps."""
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=issuer)


def is_safe_redirect_url(url: str) -> bool:
    """Validate that a redirect URL uses http/https and has a valid network location.

    Blocks javascript:, data:, file:, vbscript:, and protocol-relative open redirects.
    """
    if not url or not isinstance(url, str):
        return False
    cleaned = url.strip()
    if cleaned.startswith("//"):
        return False
    parsed = urlparse(cleaned)
    if parsed.scheme.lower() not in {"http", "https"}:
        return False
    if not parsed.netloc:
        return False
    return True
