"""Optional AI assistant using Gemini or OpenAI REST APIs with graceful fallback."""

from typing import Optional

import httpx

from app.core.config import get_settings


def _active_provider() -> Optional[str]:
    settings = get_settings()
    pref = settings.AI_PROVIDER.lower()
    if pref == "gemini" and settings.GEMINI_API_KEY:
        return "gemini"
    if pref == "openai" and settings.OPENAI_API_KEY:
        return "openai"
    if settings.GEMINI_API_KEY:
        return "gemini"
    if settings.OPENAI_API_KEY:
        return "openai"
    return None


def generate_ai_text(prompt: str) -> tuple[bool, str, Optional[str]]:
    """Call Gemini or OpenAI if configured; return (configured, provider_name, text)."""
    settings = get_settings()
    provider = _active_provider()
    if not provider:
        return False, "none", None

    try:
        if provider == "gemini":
            url = (
                "https://generativelanguage.googleapis.com/v1beta/models/"
                f"gemini-2.0-flash:generateContent?key={settings.GEMINI_API_KEY}"
            )
            resp = httpx.post(
                url,
                json={"contents": [{"parts": [{"text": prompt}]}]},
                timeout=20.0,
            )
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            return True, "gemini", text

        resp = httpx.post(
            "https://api.openai.com/v1/chat/completions",
            headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
            json={
                "model": "gpt-4o-mini",
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.7,
            },
            timeout=20.0,
        )
        resp.raise_for_status()
        data = resp.json()
        text = data["choices"][0]["message"]["content"].strip()
        return True, "openai", text
    except Exception:
        return False, provider, None
