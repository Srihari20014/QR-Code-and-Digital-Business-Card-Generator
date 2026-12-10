"""Thin REST API client connecting Streamlit frontend to the FastAPI backend."""

import os
from typing import Any, Dict, Optional

import httpx
import streamlit as st

def _resolve_backend_url() -> str:
    env_url = os.getenv("BACKEND_BASE_URL")
    if env_url:
        return env_url.rstrip("/")
    try:
        secret_url = st.secrets.get("BACKEND_BASE_URL")
        if secret_url:
            return str(secret_url).rstrip("/")
    except Exception:
        pass
    return "http://127.0.0.1:8000"


BACKEND_URL = _resolve_backend_url()


class APIClient:
    """Stateless wrapper around httpx using Streamlit session_state tokens."""

    def __init__(self, base_url: str = BACKEND_URL) -> None:
        self.base_url = base_url

    def _headers(self) -> Dict[str, str]:
        token = st.session_state.get("access_token")
        return {"Authorization": f"Bearer {token}"} if token else {}

    def _try_refresh(self) -> bool:
        refresh_tok = st.session_state.get("refresh_token")
        if not refresh_tok:
            return False
        try:
            resp = httpx.post(
                f"{self.base_url}/api/auth/refresh",
                json={"refresh_token": refresh_tok},
                timeout=10.0,
            )
            if resp.status_code == 200:
                data = resp.json()
                st.session_state["access_token"] = data["access_token"]
                st.session_state["refresh_token"] = data["refresh_token"]
                st.session_state["user"] = data["user"]
                return True
        except Exception:
            pass
        return False

    def request(
        self,
        method: str,
        path: str,
        *,
        json: Any = None,
        params: Optional[Dict[str, Any]] = None,
        files: Any = None,
        auth: bool = True,
        raw_bytes: bool = False,
    ) -> tuple[bool, Any]:
        url = f"{self.base_url}{path}"
        headers = self._headers() if auth else {}
        try:
            resp = httpx.request(
                method,
                url,
                json=json,
                params=params,
                files=files,
                headers=headers,
                timeout=20.0,
            )
            if resp.status_code == 401 and auth and self._try_refresh():
                resp = httpx.request(
                    method,
                    url,
                    json=json,
                    params=params,
                    files=files,
                    headers=self._headers(),
                    timeout=20.0,
                )
        except httpx.RequestError as exc:
            return False, f"Cannot reach backend API at {self.base_url}: {exc}"

        if resp.status_code >= 400:
            try:
                detail = resp.json().get("detail", resp.text)
            except Exception:
                detail = resp.text
            return False, detail

        if raw_bytes:
            return True, resp.content
        if resp.headers.get("content-type", "").startswith("application/json"):
            return True, resp.json()
        return True, resp.text


api = APIClient()
