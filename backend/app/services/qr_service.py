"""QR code generation (PNG, SVG, PDF, print sheets), dynamic redirects, and scan logging."""

from datetime import datetime, timezone
import hashlib
import io
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import quote

from fastapi import HTTPException, status
from PIL import Image, ImageDraw, ImageFont
import qrcode
from qrcode.image.styledpil import StyledPilImage
from qrcode.image.styles.moduledrawers.pil import (
    CircleModuleDrawer,
    RoundedModuleDrawer,
    SquareModuleDrawer,
)
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas as pdf_canvas
import segno
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import generate_slug, hash_password, is_safe_redirect_url
from app.models.models import (
    BusinessCard,
    QRCode,
    QRDestinationHistory,
    QRScanEvent,
    Subscription,
    User,
)
from app.schemas.qr import QRCreateRequest, QRCodeOut, QRUpdateRequest
from app.services.card_service import generate_vcard_text
from app.utils.validators import validate_hex_color

EC_LEVELS = {
    "L": qrcode.constants.ERROR_CORRECT_L,
    "M": qrcode.constants.ERROR_CORRECT_M,
    "Q": qrcode.constants.ERROR_CORRECT_Q,
    "H": qrcode.constants.ERROR_CORRECT_H,
}


def _qr_to_out(qr: QRCode) -> QRCodeOut:
    settings = get_settings()
    out = QRCodeOut.model_validate(qr)
    out.has_password = bool(qr.access_password_hash)
    if qr.is_dynamic:
        out.encoded_value = f"{settings.BACKEND_BASE_URL.rstrip('/')}/r/{qr.slug}"
    else:
        out.encoded_value = qr.payload_content
    return out


def build_qr_payload(
    db: Session,
    user: User,
    qr_type: str,
    card_id: Optional[int],
    destination_url: Optional[str],
    data: Dict[str, str],
) -> tuple[str, Optional[str]]:
    """Construct static payload content and optional redirect destination URL."""
    settings = get_settings()

    if qr_type == "business_card":
        if not card_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="card_id is required for a Business Card QR code.",
            )
        card = db.query(BusinessCard).filter(BusinessCard.id == card_id).first()
        if not card or (card.user_id != user.id and user.role not in {"admin", "super_admin"}):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Business card not found.")
        target = f"{settings.BACKEND_BASE_URL.rstrip('/')}/c/{card.slug}"
        return target, target

    if qr_type == "vcard":
        if card_id:
            card = db.query(BusinessCard).filter(BusinessCard.id == card_id).first()
            if not card or (card.user_id != user.id and user.role not in {"admin", "super_admin"}):
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Business card not found.")
            return generate_vcard_text(card), None
        fn = data.get("full_name", "").strip()
        if not fn:
            raise HTTPException(status_code=400, detail="full_name is required for vCard QR.")
        lines = ["BEGIN:VCARD", "VERSION:3.0", f"FN:{fn}"]
        if data.get("company"):
            lines.append(f"ORG:{data['company']}")
        if data.get("phone"):
            lines.append(f"TEL:{data['phone']}")
        if data.get("email"):
            lines.append(f"EMAIL:{data['email']}")
        lines.append("END:VCARD")
        return "\r\n".join(lines), None

    if qr_type in {"url", "social"}:
        target = (destination_url or data.get("url") or "").strip()
        if not is_safe_redirect_url(target):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Destination URL must be a valid http:// or https:// URL.",
            )
        return target, target

    if qr_type == "email":
        to_addr = data.get("email", "").strip()
        if not to_addr:
            raise HTTPException(status_code=400, detail="Email address is required.")
        subject = quote(data.get("subject", ""))
        body = quote(data.get("body", ""))
        return f"mailto:{to_addr}?subject={subject}&body={body}", None

    if qr_type == "phone":
        phone = data.get("phone", "").strip()
        if not phone:
            raise HTTPException(status_code=400, detail="Phone number is required.")
        return f"tel:{phone}", None

    if qr_type == "whatsapp":
        phone = "".join(ch for ch in data.get("phone", "") if ch.isdigit())
        if not phone:
            raise HTTPException(status_code=400, detail="WhatsApp number with country code is required.")
        msg = quote(data.get("message", ""))
        url = f"https://wa.me/{phone}?text={msg}" if msg else f"https://wa.me/{phone}"
        return url, url

    if qr_type == "wifi":
        ssid = data.get("ssid", "").strip()
        if not ssid:
            raise HTTPException(status_code=400, detail="Wi-Fi SSID is required.")
        enc = data.get("encryption", "WPA").strip()
        pwd = data.get("password", "")
        return f"WIFI:T:{enc};S:{ssid};P:{pwd};;", None

    if qr_type == "location":
        lat = data.get("latitude", "").strip()
        lng = data.get("longitude", "").strip()
        if not lat or not lng:
            raise HTTPException(status_code=400, detail="Latitude and longitude are required.")
        return f"geo:{lat},{lng}", f"https://maps.google.com/?q={lat},{lng}"

    text = (data.get("text") or destination_url or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="Text payload is required.")
    return text, None


def create_qr_code(db: Session, user: User, payload: QRCreateRequest) -> QRCodeOut:
    if payload.is_dynamic:
        sub = db.query(Subscription).filter(Subscription.user_id == user.id).first()
        limit = sub.max_dynamic_qrs if sub else 10
        count = (
            db.query(QRCode)
            .filter(QRCode.user_id == user.id, QRCode.is_dynamic.is_(True))
            .count()
        )
        if count >= limit and user.role == "user":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Plan limit reached ({limit} dynamic QR codes). Upgrade to Premium for more.",
            )

    content, redirect_dest = build_qr_payload(
        db, user, payload.qr_type, payload.card_id, payload.destination_url, payload.structured_data
    )

    if payload.is_dynamic and not redirect_dest:
        # Dynamic QR codes require a redirectable HTTP(S) destination or linked business card
        if payload.destination_url and is_safe_redirect_url(payload.destination_url):
            redirect_dest = payload.destination_url.strip()
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Dynamic QR codes require a URL, Social, WhatsApp, Location, or Business Card destination.",
            )

    slug = generate_slug(9)
    while db.query(QRCode).filter(QRCode.slug == slug).first():
        slug = generate_slug(9)

    ec = "H" if payload.error_correction not in EC_LEVELS else payload.error_correction

    qr = QRCode(
        user_id=user.id,
        card_id=payload.card_id,
        name=payload.name.strip(),
        category=payload.category.strip() or "General",
        qr_type=payload.qr_type,
        is_dynamic=payload.is_dynamic,
        slug=slug,
        payload_content=content,
        destination_url=redirect_dest,
        fg_color=validate_hex_color(payload.fg_color, "#111827"),
        bg_color=validate_hex_color(payload.bg_color, "#FFFFFF"),
        pattern_style=payload.pattern_style,
        frame_style=payload.frame_style,
        frame_label=payload.frame_label,
        error_correction=ec,
        status="active",
        expires_at=payload.expires_at,
        access_password_hash=hash_password(payload.access_password) if payload.access_password else None,
    )
    db.add(qr)
    db.flush()

    if qr.is_dynamic and redirect_dest:
        db.add(
            QRDestinationHistory(
                qr_code_id=qr.id,
                previous_destination=None,
                new_destination=redirect_dest,
                changed_by_user_id=user.id,
            )
        )

    db.commit()
    db.refresh(qr)
    return _qr_to_out(qr)


def get_owned_qr(db: Session, qr_id: int, user: User) -> QRCode:
    qr = db.query(QRCode).filter(QRCode.id == qr_id).first()
    if not qr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="QR code not found.")
    if qr.user_id != user.id and user.role not in {"admin", "super_admin"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this QR code.")
    return qr


def update_qr_code(db: Session, qr: QRCode, user: User, payload: QRUpdateRequest) -> QRCodeOut:
    settings = get_settings()
    if payload.name is not None:
        qr.name = payload.name.strip()
    if payload.category is not None:
        qr.category = payload.category.strip() or "General"
    if payload.fg_color is not None:
        qr.fg_color = validate_hex_color(payload.fg_color, qr.fg_color)
    if payload.bg_color is not None:
        qr.bg_color = validate_hex_color(payload.bg_color, qr.bg_color)
    if payload.pattern_style is not None:
        qr.pattern_style = payload.pattern_style
    if payload.frame_style is not None:
        qr.frame_style = payload.frame_style
    if payload.frame_label is not None:
        qr.frame_label = payload.frame_label
    if payload.error_correction is not None:
        qr.error_correction = payload.error_correction

    if payload.clear_expiration:
        qr.expires_at = None
    elif payload.expires_at is not None:
        qr.expires_at = payload.expires_at

    if payload.clear_access_password:
        qr.access_password_hash = None
    elif payload.access_password:
        qr.access_password_hash = hash_password(payload.access_password)

    # Dynamic destination or linked card update
    new_dest: Optional[str] = None
    if payload.card_id is not None and payload.card_id != qr.card_id:
        card = db.query(BusinessCard).filter(BusinessCard.id == payload.card_id).first()
        if not card or (card.user_id != user.id and user.role not in {"admin", "super_admin"}):
            raise HTTPException(status_code=404, detail="Linked business card not found.")
        qr.card_id = card.id
        if qr.is_dynamic:
            new_dest = f"{settings.BACKEND_BASE_URL.rstrip('/')}/c/{card.slug}"

    if payload.destination_url is not None:
        if not qr.is_dynamic:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Static QR code destinations cannot be changed after creation.",
            )
        cleaned = payload.destination_url.strip()
        if not is_safe_redirect_url(cleaned):
            raise HTTPException(status_code=400, detail="Destination URL must be valid http:// or https://.")
        new_dest = cleaned

    if new_dest and new_dest != qr.destination_url:
        db.add(
            QRDestinationHistory(
                qr_code_id=qr.id,
                previous_destination=qr.destination_url,
                new_destination=new_dest,
                changed_by_user_id=user.id,
            )
        )
        qr.destination_url = new_dest
        qr.payload_content = new_dest

    db.commit()
    db.refresh(qr)
    return _qr_to_out(qr)


def duplicate_qr_code(db: Session, user: User, qr: QRCode) -> QRCodeOut:
    clone = QRCode(
        user_id=user.id,
        card_id=qr.card_id,
        name=f"{qr.name} (Copy)",
        category=qr.category,
        qr_type=qr.qr_type,
        is_dynamic=qr.is_dynamic,
        slug=generate_slug(9),
        payload_content=qr.payload_content,
        destination_url=qr.destination_url,
        fg_color=qr.fg_color,
        bg_color=qr.bg_color,
        pattern_style=qr.pattern_style,
        frame_style=qr.frame_style,
        frame_label=qr.frame_label,
        error_correction=qr.error_correction,
        logo_url=qr.logo_url,
        status="active",
        expires_at=qr.expires_at,
    )
    db.add(clone)
    db.commit()
    db.refresh(clone)
    return _qr_to_out(clone)


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def render_qr_png(qr: QRCode, size_px: int = 600) -> bytes:
    """Render a scannable, styled PNG QR image with optional center logo and Scan Me frame."""
    settings = get_settings()
    data = (
        f"{settings.BACKEND_BASE_URL.rstrip('/')}/r/{qr.slug}"
        if qr.is_dynamic
        else qr.payload_content
    )

    # Use higher error correction automatically if a center logo is attached
    ec_key = "H" if qr.logo_url else qr.error_correction
    qr_obj = qrcode.QRCode(
        version=None,
        error_correction=EC_LEVELS.get(ec_key, qrcode.constants.ERROR_CORRECT_M),
        box_size=14,
        border=4,
    )
    qr_obj.add_data(data)
    qr_obj.make(fit=True)

    drawer = SquareModuleDrawer()
    if qr.pattern_style == "rounded":
        drawer = RoundedModuleDrawer()
    elif qr.pattern_style == "dots":
        drawer = CircleModuleDrawer()

    try:
        from qrcode.image.styles.colormasks import SolidFillColorMask

        img = qr_obj.make_image(
            image_factory=StyledPilImage,
            module_drawer=drawer,
            color_mask=SolidFillColorMask(
                back_color=_hex_to_rgb(qr.bg_color),
                front_color=_hex_to_rgb(qr.fg_color),
            ),
        ).convert("RGBA")
    except Exception:
        img = qr_obj.make_image(fill_color=qr.fg_color, back_color=qr.bg_color).convert("RGBA")

    img = img.resize((size_px, size_px), Image.Resampling.LANCZOS)

    # Optional center logo (kept <= 18% of QR width with solid padding for scannability)
    if qr.logo_url:
        rel_path = qr.logo_url.lstrip("/")
        logo_path = Path(settings.UPLOAD_DIR).parent / rel_path
        if not logo_path.exists():
            logo_path = Path(settings.UPLOAD_DIR) / qr.logo_url.replace("/uploads/", "")
        if logo_path.exists():
            try:
                logo = Image.open(logo_path).convert("RGBA")
                max_logo = int(size_px * 0.18)
                logo.thumbnail((max_logo, max_logo), Image.Resampling.LANCZOS)
                pad = 10
                bg_box = Image.new("RGBA", (logo.width + pad * 2, logo.height + pad * 2), _hex_to_rgb(qr.bg_color) + (255,))
                bg_box.paste(logo, (pad, pad), logo)
                pos = ((size_px - bg_box.width) // 2, (size_px - bg_box.height) // 2)
                img.paste(bg_box, pos, bg_box)
            except Exception:
                pass

    # Optional "SCAN ME" frame
    if qr.frame_style in {"badge", "banner"}:
        label = (qr.frame_label or "SCAN ME").strip()[:28]
        banner_h = max(64, int(size_px * 0.14))
        framed = Image.new("RGBA", (size_px + 32, size_px + banner_h + 32), _hex_to_rgb(qr.bg_color) + (255,))
        framed.paste(img, (16, 16))
        draw = ImageDraw.Draw(framed)
        fg_rgb = _hex_to_rgb(qr.fg_color)
        draw.rounded_rectangle(
            [16, size_px + 22, size_px + 16, size_px + banner_h + 12],
            radius=16,
            fill=fg_rgb,
        )
        font = ImageFont.load_default()
        bbox = draw.textbbox((0, 0), label, font=font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        draw.text(
            ((framed.width - tw) // 2, size_px + 22 + (banner_h - 10 - th) // 2),
            label,
            fill=_hex_to_rgb(qr.bg_color),
            font=font,
        )
        img = framed

    buf = io.BytesIO()
    img.convert("RGB").save(buf, format="PNG")
    return buf.getvalue()


def render_qr_svg(qr: QRCode) -> bytes:
    """Render a crisp vector SVG QR code."""
    settings = get_settings()
    data = (
        f"{settings.BACKEND_BASE_URL.rstrip('/')}/r/{qr.slug}"
        if qr.is_dynamic
        else qr.payload_content
    )
    ec = "H" if qr.logo_url else qr.error_correction
    s_qr = segno.make(data, error=ec.lower())
    buf = io.BytesIO()
    s_qr.save(buf, kind="svg", scale=8, dark=qr.fg_color, light=qr.bg_color)
    return buf.getvalue()


def render_qr_pdf(qr: QRCode) -> bytes:
    """Render a single print-ready A4 PDF poster for the QR code."""
    png_bytes = render_qr_png(qr, size_px=900)
    buf = io.BytesIO()
    c = pdf_canvas.Canvas(buf, pagesize=A4)
    w, h = A4
    c.setFont("Helvetica-Bold", 20)
    c.drawCentredString(w / 2, h - 80, qr.name)
    c.setFont("Helvetica", 11)
    c.drawCentredString(w / 2, h - 105, f"Type: {qr.qr_type.replace('_', ' ').title()} | Category: {qr.category}")
    img_reader = ImageReader(io.BytesIO(png_bytes))
    img_size = 300
    c.drawImage(img_reader, (w - img_size) / 2, h - 450, width=img_size, height=img_size)
    c.setFont("Helvetica", 10)
    c.drawCentredString(w / 2, h - 480, qr.frame_label or "Scan with your phone camera")
    c.showPage()
    c.save()
    return buf.getvalue()


def render_qr_print_sheet_pdf(qrs: List[QRCode]) -> bytes:
    """Render a multi-QR printable A4 grid sheet (3 columns x 3 rows per page)."""
    buf = io.BytesIO()
    c = pdf_canvas.Canvas(buf, pagesize=A4)
    w, h = A4
    cols, rows = 3, 3
    cell_w = w / cols
    cell_h = (h - 60) / rows

    for idx, qr in enumerate(qrs):
        if idx > 0 and idx % (cols * rows) == 0:
            c.showPage()
        pos = idx % (cols * rows)
        col = pos % cols
        row = pos // cols
        x_center = col * cell_w + cell_w / 2
        y_top = h - 40 - row * cell_h

        png_bytes = render_qr_png(qr, size_px=400)
        c.drawImage(ImageReader(io.BytesIO(png_bytes)), x_center - 60, y_top - 140, width=120, height=120)
        c.setFont("Helvetica-Bold", 9)
        c.drawCentredString(x_center, y_top - 156, qr.name[:24])
        c.setFont("Helvetica", 7)
        c.drawCentredString(x_center, y_top - 168, qr.qr_type)

    c.showPage()
    c.save()
    return buf.getvalue()


def parse_user_agent(ua: str) -> tuple[str, str, str, bool]:
    """Classify device_type, os_name, browser_name, and likely bot/preview traffic."""
    if not ua:
        return "Unknown", "Unknown", "Unknown", False
    lower = ua.lower()

    bot_markers = ("bot", "crawler", "spider", "slurp", "whatsapp", "facebookexternalhit", "twitterbot", "slackbot", "preview", "curl", "python-requests", "httpx")
    is_bot = any(m in lower for m in bot_markers)

    if "ipad" in lower or "tablet" in lower:
        device = "Tablet"
    elif "mobile" in lower or "android" in lower or "iphone" in lower:
        device = "Mobile"
    elif is_bot:
        device = "Bot"
    else:
        device = "Desktop"

    if "android" in lower:
        os_name = "Android"
    elif "iphone" in lower or "ipad" in lower or "ios" in lower:
        os_name = "iOS"
    elif "windows" in lower:
        os_name = "Windows"
    elif "mac os" in lower or "macintosh" in lower:
        os_name = "macOS"
    elif "linux" in lower:
        os_name = "Linux"
    else:
        os_name = "Other"

    if "edg" in lower:
        browser = "Edge"
    elif "chrome" in lower and "safari" in lower:
        browser = "Chrome"
    elif "firefox" in lower:
        browser = "Firefox"
    elif "safari" in lower:
        browser = "Safari"
    else:
        browser = "Other"

    return device, os_name, browser, is_bot


def record_qr_scan(
    db: Session,
    qr: QRCode,
    ip_address: str,
    user_agent: str,
    referer: Optional[str],
    country: str = "Unknown",
    region: str = "Unknown",
    city: str = "Unknown",
) -> None:
    """Record a scan event with a privacy-preserving daily visitor hash."""
    day_bucket = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    raw = f"{day_bucket}:{ip_address}:{user_agent}:{qr.id}"
    visitor_hash = hashlib.sha256(raw.encode("utf-8")).hexdigest()

    device, os_name, browser, is_bot = parse_user_agent(user_agent)

    db.add(
        QRScanEvent(
            qr_code_id=qr.id,
            visitor_hash=visitor_hash,
            user_agent=user_agent[:500] if user_agent else None,
            device_type=device,
            os_name=os_name,
            browser_name=browser,
            is_likely_bot=is_bot,
            country=country,
            region=region,
            city=city,
            referer=referer[:500] if referer else None,
        )
    )
    qr.scan_count += 1
    db.commit()
