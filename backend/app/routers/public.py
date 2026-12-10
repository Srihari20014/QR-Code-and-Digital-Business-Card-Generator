"""Public digital business card APIs, standalone mobile HTML profile, and dynamic QR redirects."""

from datetime import datetime, timezone
import html
from typing import Optional

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request, Response, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.rate_limit import client_ip, rate_limiter
from app.core.security import is_safe_redirect_url, verify_password
from app.database.session import get_db
from app.models.models import BusinessCard, QRCode
from app.schemas.card import PublicBusinessCardOut
from app.services import card_service, qr_service

router = APIRouter(tags=["Public Portal & Redirects"])


def _get_published_card(db: Session, slug: str) -> BusinessCard:
    card = db.query(BusinessCard).filter(BusinessCard.slug == slug).first()
    if not card or card.status != "published" or card.visibility == "private":
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Business card not found or not public.")
    return card


def _password_gate_html(action_url: str, title: str, error_msg: str = "") -> str:
    err_html = f'<p class="err">{html.escape(error_msg)}</p>' if error_msg else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Protected - {html.escape(title)}</title>
<style>
body{{font-family:Inter,system-ui,sans-serif;background:#111827;color:#F9FAFB;display:flex;align-items:center;justify-content:center;min-height:100vh;margin:0;padding:16px}}
.box{{background:#1F2937;border:1px solid #374151;border-radius:16px;padding:28px;max-width:380px;width:100%;box-shadow:0 20px 40px rgba(0,0,0,.35)}}
h2{{margin:0 0 8px;font-size:20px}} p{{color:#9CA3AF;font-size:14px;margin:0 0 18px}}
.err{{color:#FCA5A5;background:#7F1D1D;padding:8px 12px;border-radius:8px;font-size:13px}}
input{{width:100%;box-sizing:border-box;padding:12px;border-radius:10px;border:1px solid #4B5563;background:#111827;color:#FFF;margin-bottom:12px;font-size:15px}}
button{{width:100%;padding:12px;border:none;border-radius:10px;background:linear-gradient(135deg,#2563EB,#7C3AED);color:#FFF;font-weight:600;font-size:15px;cursor:pointer}}
</style></head>
<body><div class="box"><h2>Password Required</h2>
<p>This resource is protected by its owner. Enter the access password to continue.</p>{err_html}
<form method="post" action="{html.escape(action_url)}">
<input type="password" name="password" placeholder="Enter access password" required autofocus>
<button type="submit">Unlock</button></form></div></body></html>"""


def _resolve_dynamic_qr(db: Session, qr: QRCode, request: Request, password: Optional[str]) -> RedirectResponse | HTMLResponse:
    now = datetime.now(timezone.utc)
    if qr.expires_at:
        exp = qr.expires_at if qr.expires_at.tzinfo else qr.expires_at.replace(tzinfo=timezone.utc)
        if exp < now:
            qr.status = "expired"
            db.commit()
            return HTMLResponse(
                "<html><body style='font-family:sans-serif;text-align:center;padding:60px'><h2>QR Code Expired</h2><p>This dynamic QR code has reached its expiration date.</p></body></html>",
                status_code=410,
            )

    if qr.status != "active":
        return HTMLResponse(
            f"<html><body style='font-family:sans-serif;text-align:center;padding:60px'><h2>QR Code Unavailable</h2><p>This QR code is currently {html.escape(qr.status)}.</p></body></html>",
            status_code=410,
        )

    if qr.access_password_hash:
        if not password:
            return HTMLResponse(_password_gate_html(f"/r/{qr.slug}", qr.name), status_code=200)
        if not verify_password(password, qr.access_password_hash):
            return HTMLResponse(_password_gate_html(f"/r/{qr.slug}", qr.name, "Incorrect password."), status_code=401)

    settings = get_settings()
    target = qr.destination_url
    if qr.card_id and qr.qr_type == "business_card":
        card = db.query(BusinessCard).filter(BusinessCard.id == qr.card_id).first()
        if card:
            target = f"{settings.effective_backend_url}/c/{card.slug}"

    if not target or not is_safe_redirect_url(target):
        raise HTTPException(status_code=400, detail="QR destination is invalid or unsafe.")

    country = request.headers.get("cf-ipcountry") or request.headers.get("x-country") or "Unknown"
    region = request.headers.get("x-region") or "Unknown"
    city = request.headers.get("x-city") or "Unknown"
    qr_service.record_qr_scan(
        db=db,
        qr=qr,
        ip_address=client_ip(request),
        user_agent=request.headers.get("user-agent", ""),
        referer=request.headers.get("referer"),
        country=country,
        region=region,
        city=city,
    )
    return RedirectResponse(url=target, status_code=302)


@router.get("/r/{slug}")
def redirect_dynamic_qr(
    slug: str,
    request: Request,
    password: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    rate_limiter.check(client_ip(request), "qr_redirect", max_requests=120, window_seconds=60)
    qr = db.query(QRCode).filter(QRCode.slug == slug).first()
    if not qr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="QR code not found.")
    return _resolve_dynamic_qr(db, qr, request, password)


@router.post("/r/{slug}")
def unlock_dynamic_qr(
    slug: str,
    request: Request,
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    qr = db.query(QRCode).filter(QRCode.slug == slug).first()
    if not qr:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="QR code not found.")
    return _resolve_dynamic_qr(db, qr, request, password)


@router.get("/api/public/cards/{slug}", response_model=PublicBusinessCardOut)
def get_public_card_json(
    slug: str,
    password: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    card = _get_published_card(db, slug)
    if card.access_password_hash:
        if not password or not verify_password(password, card.access_password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Password required or incorrect for this business card.",
            )
    card.view_count += 1
    db.commit()
    return card_service.build_public_card_dto(card)


@router.get("/api/public/cards/{slug}/vcard")
def download_public_vcard(
    slug: str,
    password: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    card = _get_published_card(db, slug)
    if card.access_password_hash:
        if not password or not verify_password(password, card.access_password_hash):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Password required.")
    vcf = card_service.generate_vcard_text(card)
    safe_fn = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in card.full_name)[:40] or "contact"
    return Response(
        content=vcf,
        media_type="text/vcard; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_fn}.vcf"'},
    )


@router.post("/api/public/cards/{slug}/report")
def report_public_card(
    slug: str,
    request: Request,
    reason: str = Query(..., min_length=3, max_length=255),
    db: Session = Depends(get_db),
):
    rate_limiter.check(client_ip(request), "report_card", max_requests=5, window_seconds=60)
    card = _get_published_card(db, slug)
    card.is_reported = True
    card.report_reason = reason.strip()
    db.commit()
    return {"message": "Report submitted for administrator review."}


def _render_public_card_html(card: BusinessCard, password_query: str = "") -> str:
    dto = card_service.build_public_card_dto(card)
    esc = html.escape
    initials = "".join(p[0].upper() for p in dto.full_name.split()[:2]) or "QR"
    avatar_html = (
        f'<img src="{esc(dto.profile_photo_url)}" alt="{esc(dto.full_name)}" class="avatar"/>'
        if dto.profile_photo_url
        else f'<div class="avatar avatar-fallback">{esc(initials)}</div>'
    )
    logo_html = (
        f'<img src="{esc(dto.company_logo_url)}" alt="Logo" class="company-logo"/>'
        if dto.company_logo_url
        else ""
    )

    actions = []
    if dto.mobile_number:
        actions.append(f'<a class="btn" href="tel:{esc(dto.mobile_number)}">Call</a>')
    if dto.email:
        actions.append(f'<a class="btn" href="mailto:{esc(dto.email)}">Email</a>')
    if dto.whatsapp_number:
        wa_num = "".join(c for c in dto.whatsapp_number if c.isdigit())
        actions.append(f'<a class="btn" target="_blank" href="https://wa.me/{esc(wa_num)}">WhatsApp</a>')
    if dto.website:
        actions.append(f'<a class="btn" target="_blank" href="{esc(dto.website)}">Website</a>')
    if dto.portfolio_url:
        actions.append(f'<a class="btn" target="_blank" href="{esc(dto.portfolio_url)}">Portfolio</a>')

    vcard_url = f"/api/public/cards/{esc(dto.slug)}/vcard"
    if password_query:
        vcard_url += f"?password={esc(password_query)}"

    socials_html = "".join(
        f'<a class="social-pill" target="_blank" href="{esc(s.url)}">{esc(s.label or s.platform)}</a>'
        for s in dto.social_links
    )

    enquiry_section = ""
    if dto.allow_enquiries:
        enquiry_section = f"""
        <section class="panel">
          <h3>Send an Enquiry</h3>
          <form id="enquiryForm">
            <input name="visitor_name" placeholder="Your full name *" required>
            <input name="visitor_email" type="email" placeholder="Your email *" required>
            <input name="visitor_phone" placeholder="Phone number (optional)">
            <input name="visitor_company" placeholder="Company (optional)">
            <textarea name="message" rows="3" placeholder="How can I help you? *" required></textarea>
            <label class="consent"><input type="checkbox" name="consent_given" checked required> I consent to sharing these details for follow-up.</label>
            <button type="submit" class="btn-primary">Send Message</button>
            <div id="enqStatus" class="status-msg"></div>
          </form>
        </section>"""

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(dto.full_name)} - Digital Business Card</title>
<meta property="og:title" content="{esc(dto.full_name)} | {esc(dto.designation or dto.company or 'Digital Business Card')}">
<meta property="og:description" content="{esc((dto.bio or '')[:160])}">
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap" rel="stylesheet">
<style>
:root{{--bg:{esc(dto.background_color)};--accent:{esc(dto.accent_color)};--txt:{esc(dto.text_color)};--btn:{esc(dto.button_color)};}}
*{{box-sizing:border-box}}
body{{margin:0;font-family:'{esc(dto.font_family)}',Inter,system-ui,sans-serif;background:#F3F4F6;color:#111827;padding:20px 14px}}
.wrap{{max-width:460px;margin:0 auto}}
.card{{background:var(--bg);color:var(--txt);border-radius:24px;overflow:hidden;box-shadow:0 20px 50px rgba(17,24,39,.14);border:1px solid rgba(128,128,128,.16)}}
.hero{{height:110px;background:linear-gradient(135deg,var(--accent),#7C3AED);position:relative;padding:14px 18px;display:flex;justify-content:flex-end;align-items:flex-start}}
.company-logo{{max-height:40px;max-width:120px;border-radius:8px;background:rgba(255,255,255,.92);padding:4px}}
.body{{padding:0 24px 26px;text-align:{'left' if dto.layout_style=='left-aligned' else 'center'}}}
.avatar{{width:92px;height:92px;border-radius:50%;object-fit:cover;border:4px solid var(--bg);margin-top:-46px;position:relative;background:#E5E7EB}}
.avatar-fallback{{display:inline-flex;align-items:center;justify-content:center;font-size:28px;font-weight:700;background:linear-gradient(135deg,var(--accent),#7C3AED);color:#FFF}}
h1{{margin:12px 0 4px;font-size:24px;font-weight:700}}
.role{{font-size:15px;font-weight:600;color:var(--accent);margin:0 0 4px}}
.company{{font-size:14px;opacity:.8;margin:0 0 14px}}
.bio{{font-size:14px;line-height:1.55;opacity:.9;margin:0 0 18px}}
.actions{{display:grid;grid-template-columns:repeat(auto-fit,minmax(100px,1fr));gap:8px;margin-bottom:14px}}
.btn{{display:inline-block;text-align:center;padding:10px 12px;border-radius:12px;background:var(--btn);color:#FFF;text-decoration:none;font-weight:600;font-size:13px}}
.btn-outline{{display:block;width:100%;padding:11px;border-radius:12px;border:1.5px solid var(--accent);color:var(--accent);text-decoration:none;font-weight:600;font-size:14px;text-align:center;margin-bottom:10px;background:transparent;cursor:pointer}}
.meta{{font-size:13px;opacity:.85;margin:12px 0;text-align:left}}
.socials{{display:flex;flex-wrap:wrap;gap:8px;justify-content:{'flex-start' if dto.layout_style=='left-aligned' else 'center'};margin-top:14px}}
.social-pill{{padding:7px 13px;border-radius:999px;background:rgba(124,58,237,.12);color:var(--accent);text-decoration:none;font-size:13px;font-weight:600}}
.panel{{background:#FFF;color:#111827;border-radius:20px;padding:20px;margin-top:16px;box-shadow:0 10px 25px rgba(17,24,39,.07)}}
.panel h3{{margin:0 0 12px;font-size:17px}}
.panel input,.panel textarea{{width:100%;padding:10px 12px;border:1px solid #D1D5DB;border-radius:10px;margin-bottom:10px;font-family:inherit;font-size:14px}}
.consent{{display:flex;gap:8px;align-items:flex-start;font-size:12px;color:#4B5563;margin-bottom:12px}}
.consent input{{width:auto;margin-top:2px}}
.btn-primary{{width:100%;padding:11px;border:none;border-radius:10px;background:linear-gradient(135deg,#2563EB,#7C3AED);color:#FFF;font-weight:600;font-size:14px;cursor:pointer}}
.status-msg{{font-size:13px;margin-top:8px;font-weight:500}}
.footer-actions{{text-align:center;margin-top:14px;font-size:12px;color:#6B7280}}
.footer-actions button{{background:none;border:none;color:#6B7280;text-decoration:underline;cursor:pointer;font-size:12px}}
</style>
</head>
<body>
<div class="wrap">
  <div class="card">
    <div class="hero">{logo_html}</div>
    <div class="body">
      {avatar_html}
      <h1>{esc(dto.full_name)}</h1>
      {f'<p class="role">{esc(dto.designation)}</p>' if dto.designation else ''}
      {f'<p class="company">{esc(dto.company)}</p>' if dto.company else ''}
      {f'<p class="bio">{esc(dto.bio)}</p>' if dto.bio else ''}
      <div class="actions">{''.join(actions)}</div>
      <a class="btn-outline" href="{vcard_url}">Save Contact (.vcf)</a>
      <button class="btn-outline" onclick="shareCard()">Share Business Card</button>
      {f'<div class="meta"><strong>Address:</strong> {esc(dto.office_address)}</div>' if dto.office_address else ''}
      <div class="socials">{socials_html}</div>
    </div>
  </div>
  {enquiry_section}
  <div class="footer-actions">
    Powered by <strong>QR Code and Digital Business Card Generator</strong> ·
    <button onclick="reportCard()">Report Card</button>
  </div>
</div>
<script>
async function shareCard(){{
  if(navigator.share){{await navigator.share({{title:'{esc(dto.full_name)}',url:window.location.href}}).catch(()=>{{}});}}
  else{{await navigator.clipboard.writeText(window.location.href);alert('Card link copied to clipboard!');}}
}}
async function reportCard(){{
  const reason = prompt('Reason for reporting this card:');
  if(!reason || reason.trim().length < 3) return;
  const res = await fetch('/api/public/cards/{esc(dto.slug)}/report?reason=' + encodeURIComponent(reason), {{method:'POST'}});
  const data = await res.json();
  alert(data.message || 'Submitted');
}}
const form = document.getElementById('enquiryForm');
if(form){{
  form.addEventListener('submit', async (e) => {{
    e.preventDefault();
    const fd = new FormData(form);
    const body = Object.fromEntries(fd.entries());
    body.consent_given = true;
    const res = await fetch('/api/public/cards/{esc(dto.slug)}/enquiries', {{
      method:'POST', headers:{{'Content-Type':'application/json'}}, body: JSON.stringify(body)
    }});
    const st = document.getElementById('enqStatus');
    if(res.ok){{ st.style.color='#059669'; st.textContent='Enquiry sent successfully!'; form.reset(); }}
    else{{ const err = await res.json(); st.style.color='#DC2626'; st.textContent=err.detail || 'Could not send enquiry.'; }}
  }});
}}
</script>
</body></html>"""


@router.get("/c/{slug}", response_class=HTMLResponse)
def view_public_card_html(
    slug: str,
    password: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    raw_card = db.query(BusinessCard).filter(BusinessCard.slug == slug).first()
    if not raw_card or raw_card.status != "published" or raw_card.visibility == "private":
        return HTMLResponse(
            "<html><body style='font-family:Inter,sans-serif;text-align:center;padding:60px;background:#F8FAFC;color:#111827'>"
            "<h2>Business Card Unavailable</h2>"
            "<p style='color:#4B5563'>This digital business card is currently a draft, private, or unpublished. Ask the card owner to publish it.</p>"
            "</body></html>",
            status_code=404,
        )
    card = raw_card
    if card.access_password_hash:
        if not password:
            return HTMLResponse(_password_gate_html(f"/c/{slug}", card.full_name), status_code=200)
        if not verify_password(password, card.access_password_hash):
            return HTMLResponse(_password_gate_html(f"/c/{slug}", card.full_name, "Incorrect password."), status_code=401)
    card.view_count += 1
    db.commit()
    return HTMLResponse(_render_public_card_html(card, password or ""))


@router.post("/c/{slug}", response_class=HTMLResponse)
def unlock_public_card_html(
    slug: str,
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    card = _get_published_card(db, slug)
    if card.access_password_hash and not verify_password(password, card.access_password_hash):
        return HTMLResponse(_password_gate_html(f"/c/{slug}", card.full_name, "Incorrect password."), status_code=401)
    card.view_count += 1
    db.commit()
    return HTMLResponse(_render_public_card_html(card, password))
