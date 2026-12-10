# Project Explanation & Viva Guide
**QR Code and Digital Business Card Generator**

This guide explains how the project works end to end in plain language so you can confidently present and explain every part of it.

---

## 1. Two-Tier Architecture (Why Both FastAPI and Streamlit?)

- **Streamlit (`frontend/`):** Renders the web UI (Top Navigation Bar, Live Card Studio, QR Studio, Plotly Analytics Dashboards, Admin Portal). It contains **no SQL or business logic** — it only sends HTTP requests to FastAPI via `frontend/services/api_client.py`.
- **FastAPI (`backend/app/`):** Acts as the single source of truth for security, database operations, QR image/PDF rendering, dynamic redirects, and analytics.
- **Why separate them?**
  1. **Security:** Password hashes, JWT secrets, and RBAC checks never touch the frontend. Even if someone edits frontend parameters, FastAPI enforces ownership (`card.user_id == current_user.id`) and role checks (`require_roles("admin", "super_admin")`).
  2. **Independent Public Links:** When a stranger scans a QR code on their phone, the request goes straight to FastAPI (`GET /r/{slug}` -> `GET /c/{slug}`) without needing Streamlit login.

---

## 2. How the Core Workflows Work

### A. Registration, Login & Security
1. **Register (`POST /api/auth/register`):** Validates email uniqueness and password strength, hashes the password with **Argon2** (`core/security.py`), creates a `User`, `UserProfile`, and `Subscription` (`free` plan), and issues a 6-digit email OTP (stored hashed in `email_verifications`).
2. **Verify & Login (`POST /api/auth/verify-email`, `POST /api/auth/login`):** Checks failed login lockout (5 attempts -> 15 min lock), optional TOTP 2FA (`pyotp`), and issues:
   - Short-lived **Access JWT** (30 mins)
   - Rotating **Refresh JWT** (7 days, or 30 days with Remember Me) stored hashed in `refresh_tokens`.
3. **Refresh Rotation (`POST /api/auth/refresh`):** Revokes the old refresh token `jti` and issues a fresh pair so stolen tokens cannot be reused.

### B. Digital Business Cards & Live Preview
- While you edit fields in `frontend/views/cards_studio.py`, `frontend/components/card_preview.py` renders a live HTML smartphone mockup immediately.
- Saving sends JSON to `POST /api/cards` or `PUT /api/cards/{id}`:
  - Generates an unpredictable URL slug (`secrets.token_urlsafe`).
  - Saves a snapshot in `card_revisions` so version history is preserved.
  - Privacy flags (`hide_phone`, `hide_email`, `hide_address`, `access_password`) are enforced in `card_service.build_public_card_dto()` before returning public data or `.vcf` vCards.

### C. Static vs. Dynamic QR Codes (Key Feature)
- **Static QR:** Encodes the actual payload (e.g., Wi-Fi credentials, vCard text, or URL) directly into the QR matrix. It works offline/permanently, so its destination cannot change later.
- **Dynamic QR:** Encodes a permanent short redirect URL on your FastAPI server:
  `http://<backend>/r/<random-slug>`
  1. Visitor scans the QR -> hits `GET /r/{slug}` in `backend/app/routers/public.py`.
  2. Backend checks `status == "active"`, `expires_at`, and optional password.
  3. Backend validates the target URL (`is_safe_redirect_url` blocks `javascript:` / open redirects).
  4. Backend logs a `QRScanEvent` (salted daily `visitor_hash`, device/OS/browser from `User-Agent`, and `is_likely_bot` flag).
  5. Backend returns HTTP `302` redirecting to the current destination!
  6. If the owner later updates the destination URL (`PUT /api/qr/{id}`), the printed QR image keeps working and `qr_destination_history` records the change.

### D. Analytics & Bot Filtering
- `backend/app/services/analytics_service.py` queries `qr_scan_events` and distinguishes:
  - **Raw Scan Requests:** Every hit to `/r/{slug}`.
  - **Likely Human Visits:** Excludes bots/crawlers/link-previews (`curl`, `whatsapp`, `twitterbot`, etc.).
  - **Estimated Unique Visitors:** Count of distinct salted daily `visitor_hash` values among human scans (never storing raw personal IP logs).
- `frontend/components/charts.py` plots these with **Plotly** (trend line chart, device/OS donuts, top-QR bar chart, and weekday × hour heatmap) and supports **CSV (Pandas)** and **PDF (ReportLab)** exports.

### E. Admin & Super Admin Portal
- Protected on the backend by `require_roles("admin", "super_admin")` (and `require_roles("super_admin")` for creating admins or changing roles).
- Lets admins activate/suspend users, upgrade users to `premium`, moderate reported cards, disable malicious QRs, inspect platform growth charts, and review immutable `audit_logs`.

---

## 3. Quick Viva / Interview Q&A

- **Q: Why use SQLAlchemy + Alembic instead of raw SQL tables on startup?**
  - SQLAlchemy prevents SQL injection via parameterized ORM queries and supports switching between SQLite (local dev) and MySQL 8 (production) without rewriting queries. Alembic versions every schema change cleanly via `alembic upgrade head`.
- **Q: How do you ensure a user cannot view or edit another user's private card?**
  - Every `/api/cards/{id}` and `/api/qr/{id}` endpoint calls `get_owned_card` / `get_owned_qr`, which checks `resource.user_id == current_user.id` on the backend and returns HTTP `403 Forbidden` otherwise.
- **Q: What happens if no AI API key is configured?**
  - `backend/app/services/ai_service.py` gracefully falls back to clean rule-based/data-driven summaries so the entire application remains 100% usable with zero external dependencies.
