"""Live interactive smartphone preview component for digital business cards."""

import html
from typing import Any, Dict, List

import streamlit as st

from frontend.services.api_client import BACKEND_URL


def _resolve_img(url: str | None) -> str | None:
    if not url:
        return None
    if url.startswith("http"):
        return url
    return f"{BACKEND_URL}{url}"


def render_live_card_preview(card: Dict[str, Any], social_links: List[Dict[str, Any]] | None = None) -> None:
    """Render a responsive phone-framed live preview of a business card."""
    esc = html.escape
    full_name = esc(card.get("full_name") or "Your Name")
    designation = esc(card.get("designation") or "Your Role / Title")
    company = esc(card.get("company") or "")
    bio = esc(card.get("bio") or "Your concise professional biography appears here.")

    bg = esc(card.get("background_color") or "#FFFFFF")
    accent = esc(card.get("accent_color") or "#2563EB")
    txt = esc(card.get("text_color") or "#111827")
    btn = esc(card.get("button_color") or "#2563EB")
    font = esc(card.get("font_family") or "Inter")
    layout = card.get("layout_style") or "centered"
    align = "left" if layout == "left-aligned" else "center"

    initials = "".join(p[0].upper() for p in (card.get("full_name") or "QR").split()[:2]) or "QR"
    photo_url = _resolve_img(card.get("profile_photo_url"))
    logo_url = _resolve_img(card.get("company_logo_url"))

    avatar_html = (
        f'<img src="{esc(photo_url)}" style="width:74px;height:74px;border-radius:50%;object-fit:cover;border:3px solid {bg};margin-top:-37px;background:#E5E7EB;" />'
        if photo_url
        else f'<div style="width:74px;height:74px;border-radius:50%;display:inline-flex;align-items:center;justify-content:center;font-weight:700;font-size:22px;color:#FFF;background:linear-gradient(135deg,{accent},#7C3AED);border:3px solid {bg};margin-top:-37px;">{esc(initials)}</div>'
    )
    logo_html = (
        f'<img src="{esc(logo_url)}" style="max-height:28px;border-radius:6px;background:rgba(255,255,255,.9);padding:3px;" />'
        if logo_url
        else ""
    )

    chips = []
    if not card.get("hide_phone") and card.get("mobile_number"):
        chips.append("Call")
    if not card.get("hide_email") and card.get("email"):
        chips.append("Email")
    if not card.get("hide_phone") and card.get("whatsapp_number"):
        chips.append("WhatsApp")
    if card.get("website"):
        chips.append("Website")
    if not chips:
        chips = ["Call", "Email", "Website"]

    buttons_html = "".join(
        f'<span style="background:{btn};color:#FFF;padding:7px 12px;border-radius:9px;font-size:11.5px;font-weight:600;display:inline-block;">{esc(ch)}</span>'
        for ch in chips
    )

    links = social_links if social_links is not None else card.get("social_links", [])
    socials_html = "".join(
        f'<span style="background:rgba(124,58,237,0.12);color:{accent};padding:4px 10px;border-radius:999px;font-size:11px;font-weight:600;display:inline-block;">{esc(s.get("label") or s.get("platform") or "Link")}</span>'
        for s in links
    )

    company_block = f'<div style="font-size:12px;opacity:.75;margin-top:2px;">{company}</div>' if company else ""
    justify = "flex-start" if align == "left" else "center"

    # Build a single-line HTML string with zero leading indentation so Markdown never turns tags into code blocks
    parts = [
        '<div class="phone-shell">',
        '<div class="phone-notch"><div class="phone-notch-pill"></div></div>',
        f'<div style="background:{bg};color:{txt};font-family:\'{font}\',Inter,sans-serif;min-height:420px;">',
        f'<div style="height:82px;background:linear-gradient(135deg,{accent},#7C3AED);padding:12px 14px;display:flex;justify-content:flex-end;align-items:flex-start;">{logo_html}</div>',
        f'<div style="padding:0 18px 22px;text-align:{align};">',
        avatar_html,
        f'<div style="font-size:19px;font-weight:700;margin-top:8px;">{full_name}</div>',
        f'<div style="font-size:12.5px;font-weight:600;color:{accent};margin-top:2px;">{designation}</div>',
        company_block,
        f'<div style="font-size:12px;line-height:1.5;opacity:.88;margin:10px 0 14px;">{bio}</div>',
        f'<div style="display:flex;flex-wrap:wrap;gap:6px;justify-content:{justify};margin-bottom:10px;">{buttons_html}</div>',
        f'<div style="border:1.5px solid {accent};color:{accent};border-radius:10px;padding:7px;font-size:12px;font-weight:600;text-align:center;margin-bottom:10px;">Save Contact (.vcf)</div>',
        f'<div style="display:flex;flex-wrap:wrap;gap:6px;justify-content:{justify};">{socials_html}</div>',
        '</div>',
        '</div>',
        '</div>',
    ]
    st.markdown("".join(parts), unsafe_allow_html=True)
