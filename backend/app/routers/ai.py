"""Optional AI assistant endpoints (fully functional fallback when no API key is configured)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.database.session import get_db
from app.models.models import Campaign, User
from app.schemas.ai import AIBioRequest, AIDesignRequest, AIImproveTextRequest, AIResponse
from app.services import ai_service, analytics_service

router = APIRouter(prefix="/api/ai", tags=["AI Assistant"])


@router.post("/bio", response_model=AIResponse)
def generate_bio(payload: AIBioRequest, current_user: User = Depends(get_current_user)):
    prompt = (
        f"Write a concise 2-3 sentence {payload.tone} digital business card biography for "
        f"{payload.full_name}, {payload.role}"
        f"{' at ' + payload.company if payload.company else ''}. "
        f"Focus areas: {payload.skills_or_focus or 'leadership and innovation'}."
    )
    ok, provider, text = ai_service.generate_ai_text(prompt)
    if ok and text:
        return AIResponse(ai_configured=True, provider=provider, result=text)

    fallback = (
        f"{payload.full_name} is a {payload.role}"
        f"{f' at {payload.company}' if payload.company else ''}, focused on "
        f"{payload.skills_or_focus or 'delivering measurable value and building lasting partnerships'}. "
        f"Connect directly using the links on this card to collaborate."
    )
    return AIResponse(ai_configured=False, provider="template-fallback", result=fallback)


@router.post("/improve-text", response_model=AIResponse)
def improve_text(payload: AIImproveTextRequest, current_user: User = Depends(get_current_user)):
    prompt = f"Rewrite the following business card text for {payload.goal}. Keep it concise:\n\n{payload.text}"
    ok, provider, text = ai_service.generate_ai_text(prompt)
    if ok and text:
        return AIResponse(ai_configured=True, provider=provider, result=text)
    return AIResponse(
        ai_configured=False,
        provider="template-fallback",
        result=payload.text.strip() + " (Tip: Configure GEMINI_API_KEY or OPENAI_API_KEY in .env for AI rewriting.)",
    )


@router.post("/design-suggestions", response_model=AIResponse)
def design_suggestions(payload: AIDesignRequest, current_user: User = Depends(get_current_user)):
    prompt = (
        f"Suggest a digital business card color palette (hex codes), font pairing, and layout style "
        f"for a {payload.role} in {payload.industry} with a {payload.vibe} vibe."
    )
    ok, provider, text = ai_service.generate_ai_text(prompt)
    if ok and text:
        return AIResponse(ai_configured=True, provider=provider, result=text)

    fallback = (
        f"Recommended for {payload.role} ({payload.industry}):\n"
        f"- Template: Nordic Minimal or Executive Navy\n"
        f"- Palette: Background #FFFFFF, Accent #2563EB, Text #111827\n"
        f"- Font: Inter | Layout: Centered profile with clean quick-action buttons."
    )
    return AIResponse(ai_configured=False, provider="rule-based", result=fallback)


@router.get("/analytics-summary", response_model=AIResponse)
def analytics_summary(
    days: int = 30,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ov = analytics_service.get_overview(db, current_user, days=days)
    prompt = (
        f"Summarize these real QR analytics in 3 clear bullet points without inventing numbers: "
        f"cards={ov.total_cards}, published={ov.published_cards}, qrs={ov.total_qrs}, "
        f"raw_scans={ov.total_scan_requests}, human_scans={ov.likely_human_scans}, "
        f"unique_visitors_est={ov.estimated_unique_visitors}, top_qr={ov.most_scanned_qr}, top_card={ov.most_popular_card}."
    )
    ok, provider, text = ai_service.generate_ai_text(prompt)
    if ok and text:
        return AIResponse(ai_configured=True, provider=provider, result=text)

    summary = (
        f"Over the last {days} days, your {ov.active_qrs} active QR codes recorded "
        f"{ov.total_scan_requests} raw scan requests ({ov.likely_human_scans} likely human visits, "
        f"~{ov.estimated_unique_visitors} estimated unique visitors). "
        f"Top QR: {ov.most_scanned_qr or 'None yet'} | Top Card: {ov.most_popular_card or 'None yet'}."
    )
    return AIResponse(ai_configured=False, provider="data-summary", result=summary)


@router.get("/campaign-suggestions", response_model=AIResponse)
def campaign_suggestions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    camps = db.query(Campaign).filter(Campaign.user_id == current_user.id).all()
    if not camps:
        return AIResponse(
            ai_configured=False,
            provider="data-summary",
            result="You have no campaigns yet. Create one for your next event or portfolio drop and link dynamic QR codes to compare scan performance.",
        )
    summary = ", ".join(f"{c.name} ({c.status})" for c in camps[:5])
    ok, provider, text = ai_service.generate_ai_text(
        f"Give 3 concise optimization tips for these QR campaigns: {summary}"
    )
    if ok and text:
        return AIResponse(ai_configured=True, provider=provider, result=text)
    return AIResponse(
        ai_configured=False,
        provider="rule-based",
        result=f"Active campaigns tracked: {summary}. Add 'SCAN ME' frames and place dynamic QRs on print materials to compare channel engagement.",
    )
