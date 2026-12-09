# System Architecture & Database Design

## 1. High-Level Architecture

The **QR Code and Digital Business Card Generator** uses a clean two-tier architecture:

```
┌───────────────────────────┐        REST / JSON / Files        ┌─────────────────────────────────┐
│   Streamlit Frontend      │ ────────────────────────────────▶ │   FastAPI Backend               │
│   (frontend/app.py)       │                                   │   (backend/app/main.py)         │
│   - Auth & User Portal    │ ◀──────────────────────────────── │   - JWT + Argon2 + RBAC         │
│   - Live Card Studio      │                                   │   - Card & QR Generation        │
│   - QR Studio & Analytics │                                   │   - Dynamic Redirect (/r/{slug})│
│   - Admin Portal          │                                   │   - Mobile Public Card (/c/{slug})
└───────────────────────────┘                                   └───────────────┬─────────────────┘
                                                                                │ SQLAlchemy ORM
                                                                                ▼
                                                                ┌─────────────────────────────────┐
                                                                │   MySQL 8 (or SQLite in dev)    │
                                                                │   Managed via Alembic           │
                                                                └─────────────────────────────────┘
```

### Why This Separation Matters
1. **Security:** The Streamlit frontend never talks directly to the database or stores password hashes. Every permission check (`user`, `admin`, `super_admin`) and ownership check happens inside FastAPI.
2. **Independent Public QR Redirects:** When someone scans a dynamic QR code on their phone, the request hits FastAPI directly at `GET /r/{slug}` — FastAPI verifies status/expiry, logs the `QRScanEvent`, and issues an HTTP `302` redirect to the target URL or mobile public card `/c/{slug}` without requiring Streamlit login.

## 2. Database Relationship Summary (18 Tables)

- **Identity & Auth:** `users` 1:1 `user_profiles`, `users` 1:1 `subscriptions`, `users` 1:N `refresh_tokens`, `email_verifications`, `password_reset_tokens`, `notifications`, `audit_logs`.
- **Digital Business Cards:** `card_templates` 1:N `business_cards`, `business_cards` 1:N `card_social_links`, `business_cards` 1:N `card_revisions`, `business_cards` 1:N `contact_leads`.
- **QR & Analytics:** `business_cards` 1:N `qr_codes`, `qr_codes` 1:N `qr_scan_events`, `qr_codes` 1:N `qr_destination_history`.
- **Campaigns:** `campaigns` N:M `qr_codes` via `campaign_qr_codes`.
