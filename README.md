# QR Code and Digital Business Card Generator

A full-stack SaaS web application built with **FastAPI**, **Streamlit**, **SQLAlchemy**, **Alembic**, **MySQL**, **Plotly**, **Argon2/JWT**, and **ReportLab** for designing digital business cards, generating static & dynamic QR codes, tracking real scan analytics, managing campaigns/leads, and administering platform users.

---

## Key Features

- **Three Portals:**
  - **User Portal (Streamlit):** SaaS Dashboard, Live Smartphone Card Studio, 10-Type QR Code Studio, Dynamic QR Management, Interactive Plotly Analytics, Campaign & Lead Management, Profile & 2FA Security Settings.
  - **Public Visitor Portal (`/c/{slug}` & Streamlit Public View):** Mobile-first business card page without login, `.vcf` vCard contact download, WhatsApp/Call/Email actions, privacy-aware fields, optional password gate, and contact enquiry form.
  - **Admin & Super Admin Portal:** Platform KPIs, user activation/suspension, card moderation & report clearing, QR disabling, audit logs, and Super Admin role/admin creation.
- **Dynamic QR Engine (`/r/{slug}`):** Unpredictable slugs, instant destination updates without reprinting, destination change history, pause/resume, expiration dates, bot/preview filtering, and approximate IP/device analytics.
- **Optional AI Assistant:** Supports Gemini API or OpenAI API (with automatic clean fallback if no API key is configured).

---

## Project Structure

```text
QR-Code-and-Digital-Business-Card-Generator/
├── frontend/
│   ├── app.py                  # Streamlit entrypoint & navigation
│   ├── components/             # Live card mockup & Plotly chart builders
│   ├── services/api_client.py  # REST client with auto JWT refresh
│   ├── styles/theme.py         # Custom Navy/Blue/Violet SaaS theme
│   └── views/                  # Modular UI pages
├── backend/
│   ├── alembic/                # Database migrations
│   ├── app/
│   │   ├── core/               # Config, Argon2/JWT security, RBAC, rate limiter
│   │   ├── database/           # Engine, SessionLocal, template seeder
│   │   ├── models/             # 18 normalized SQLAlchemy models
│   │   ├── schemas/            # Pydantic v2 validation schemas
│   │   ├── services/           # Auth, Card, QR, Analytics, AI, Email logic
│   │   ├── routers/            # Modular FastAPI endpoints
│   │   └── main.py             # FastAPI app & /docs Swagger UI
│   └── tests/                  # Pytest integration & RBAC tests
├── docs/ARCHITECTURE.md
├── .env.example
└── requirements.txt
```

---

## Local Setup & Running (Windows PowerShell — 2 Phases at a Time)

> Tip: Copy `.env.example` to `.env` first:
> ```powershell
> Copy-Item .env.example .env
> ```
> To use **MySQL 8**, create a database `CREATE DATABASE qr_card_db;` and set `DATABASE_URL="mysql+pymysql://root:YOUR_PASSWORD@127.0.0.1:3306/qr_card_db"` in `.env`. For instant local testing without configuring MySQL, keep the default SQLite URL in `.env`.

### Phases 1 & 2: Install Dependencies, Run Alembic Migrations & Verify Auth
```powershell
pip install -r requirements.txt
cd backend
alembic upgrade head
pytest tests/test_auth.py -v
```

### Phases 3 & 4: Verify Business Cards & QR Code Studio
```powershell
pytest tests/test_cards_and_public.py tests/test_qr_and_analytics.py -v
```

### Phases 5 & 6 + 7 & 8: Verify Full Backend (Public, Analytics, Campaigns, Leads, Admin RBAC)
```powershell
pytest tests/ -v
```

### Phase 9: Launch FastAPI Backend + Streamlit Frontend
Open **Terminal 1 (FastAPI Backend)**:
```powershell
cd backend
uvicorn app.main:app --reload --port 8000
```
Open **Terminal 2 (Streamlit Frontend)**:
```powershell
streamlit run frontend/app.py
```

- **Frontend UI:** http://localhost:8501
- **Backend Swagger Docs:** http://127.0.0.1:8000/docs
- **Health Check:** http://127.0.0.1:8000/health

---

## Creating Your First Super Admin

Set `SEED_SUPERADMIN_EMAIL` and `SEED_SUPERADMIN_PASSWORD` in `.env` before starting FastAPI—`seed_defaults()` creates the Super Admin account automatically on startup.

---

## GitHub & Production Deployment

1. **Push to GitHub:**
   ```powershell
   git init
   git add .
   git commit -m "Initial release: QR Code and Digital Business Card Generator"
   git branch -M main
   git remote add origin https://github.com/<your-username>/QR-Code-and-Digital-Business-Card-Generator.git
   git push -u origin main
   ```
2. **Deploy Backend (Render or Railway):**
   - Root directory: `backend`
   - Build command: `pip install -r ../requirements.txt`
   - Start command: `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Set environment variables: `DATABASE_URL` (managed MySQL/PostgreSQL), `JWT_SECRET_KEY`, `JWT_REFRESH_SECRET_KEY`, `BACKEND_BASE_URL`, `FRONTEND_BASE_URL`, `CORS_ORIGINS`, `DEBUG=false`.
3. **Deploy Frontend (Streamlit Community Cloud):**
   - Main file path: `frontend/app.py`
   - Set secret/env var: `BACKEND_BASE_URL="https://<your-backend-domain>"`
4. **Verify Public URLs:**
   - Open `/health` and `/docs` on the deployed backend.
   - Generate a dynamic QR and scan it from a mobile phone to verify `/r/{slug}` -> `/c/{slug}` works outside localhost.
