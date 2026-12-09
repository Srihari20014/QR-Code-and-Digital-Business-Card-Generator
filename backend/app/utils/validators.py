"""Input validation and secure file upload helpers."""

from pathlib import Path
import re
import secrets
from typing import Tuple

from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings

ALLOWED_IMAGE_TYPES = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/webp": ".webp",
}

HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


def validate_hex_color(value: str, fallback: str = "#2563EB") -> str:
    """Ensure color strings are valid 6-digit hex codes."""
    if value and HEX_COLOR_RE.match(value.strip()):
        return value.strip().upper()
    return fallback


async def save_uploaded_image(file: UploadFile, subfolder: str) -> Tuple[str, str]:
    """Validate and save an uploaded image file, returning (relative_url, disk_path)."""
    settings = get_settings()
    if file.content_type not in ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image format. Allowed: PNG, JPEG, WebP.",
        )

    data = await file.read()
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if len(data) == 0 or len(data) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Image size must be between 1 byte and {settings.MAX_UPLOAD_MB} MB.",
        )

    # Verify magic bytes so spoofed Content-Type headers are rejected
    is_png = data.startswith(b"\x89PNG\r\n\x1a\n")
    is_jpg = data.startswith(b"\xff\xd8\xff")
    is_webp = data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if not (is_png or is_jpg or is_webp):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File content does not match a valid image header.",
        )

    ext = ALLOWED_IMAGE_TYPES[file.content_type]
    safe_sub = re.sub(r"[^a-zA-Z0-9_-]", "", subfolder) or "general"
    target_dir = Path(settings.UPLOAD_DIR) / safe_sub
    target_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{secrets.token_hex(12)}{ext}"
    dest = target_dir / filename
    dest.write_bytes(data)

    return f"/uploads/{safe_sub}/{filename}", str(dest)
