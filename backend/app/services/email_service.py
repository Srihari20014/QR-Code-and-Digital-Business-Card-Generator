"""Email delivery service with safe SMTP support and dev-mode logging fallback."""

from email.message import EmailMessage
import logging
import smtplib

from app.core.config import get_settings

logger = logging.getLogger("qr_card_studio.email")


def send_email(to_email: str, subject: str, body: str) -> bool:
    """Send an email via SMTP when configured; otherwise log safely in development."""
    settings = get_settings()
    if not settings.SMTP_HOST:
        logger.info("[DEV EMAIL] To=%s | Subject=%s | Body=%s", to_email, subject, body)
        return False

    msg = EmailMessage()
    msg["From"] = settings.SMTP_FROM
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
            server.starttls()
            if settings.SMTP_USER and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return True
    except Exception as exc:
        logger.warning("Failed to send SMTP email to %s: %s", to_email, exc)
        return False
