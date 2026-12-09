"""Tests for campaigns, public contact leads, RBAC enforcement, and admin moderation."""

from tests.conftest import create_user_with_role, register_and_login


def test_campaigns_leads_and_admin_rbac(client, db_session):
    _, user_h = register_and_login(client, email="maker@example.com")

    # Create card + QR + Campaign
    card = client.post(
        "/api/cards",
        json={"title": "Maker Card", "full_name": "Maker Pro", "status": "published", "visibility": "public"},
        headers=user_h,
    ).json()

    qr = client.post(
        "/api/qr/generate",
        json={"name": "Card QR", "qr_type": "business_card", "is_dynamic": True, "card_id": card["id"]},
        headers=user_h,
    ).json()

    camp = client.post(
        "/api/campaigns",
        json={"name": "Expo 2026", "category": "Conferences", "qr_code_ids": [qr["id"]]},
        headers=user_h,
    )
    assert camp.status_code == 201
    assert camp.json()["qr_code_ids"] == [qr["id"]]

    # Public enquiry submission
    enq = client.post(
        f"/api/public/cards/{card['slug']}/enquiries",
        json={
            "visitor_name": "Client One",
            "visitor_email": "client1@example.com",
            "message": "Interested in collaborating.",
            "consent_given": True,
        },
    )
    assert enq.status_code == 201
    lead_id = enq.json()["id"]

    leads = client.get("/api/leads", headers=user_h)
    assert leads.status_code == 200
    assert len(leads.json()) == 1

    assert client.put(f"/api/leads/{lead_id}", json={"status": "contacted"}, headers=user_h).status_code == 200

    # Regular user is blocked from Admin Portal endpoints
    assert client.get("/api/admin/dashboard", headers=user_h).status_code == 403

    # Create Admin and Super Admin users
    create_user_with_role(db_session, "admin@example.com", "admin")
    create_user_with_role(db_session, "super@example.com", "super_admin")

    admin_tok = client.post("/api/auth/login", json={"email": "admin@example.com", "password": "AdminPass!1"}).json()["access_token"]
    admin_h = {"Authorization": f"Bearer {admin_tok}"}

    super_tok = client.post("/api/auth/login", json={"email": "super@example.com", "password": "AdminPass!1"}).json()["access_token"]
    super_h = {"Authorization": f"Bearer {super_tok}"}

    # Admin can access dashboard & moderate cards, but NOT create new admins
    dash = client.get("/api/admin/dashboard", headers=admin_h)
    assert dash.status_code == 200
    assert dash.json()["total_cards"] >= 1

    assert (
        client.post(
            "/api/admin/admins",
            json={"full_name": "Illegal", "email": "x@example.com", "password": "StrongPass!1", "role": "admin"},
            headers=admin_h,
        ).status_code
        == 403
    )

    # Admin moderates card
    mod = client.put(
        f"/api/admin/cards/{card['id']}/moderate",
        json={"action": "unpublish", "reason": "Test moderation"},
        headers=admin_h,
    )
    assert mod.status_code == 200
    assert mod.json()["status"] == "inactive"

    # Super Admin creates a new Admin
    new_adm = client.post(
        "/api/admin/admins",
        json={"full_name": "New Admin", "email": "admin2@example.com", "password": "StrongPass!1", "role": "admin"},
        headers=super_h,
    )
    assert new_adm.status_code == 201

    # Audit logs recorded
    logs = client.get("/api/admin/audit-logs", headers=admin_h)
    assert logs.status_code == 200
    assert len(logs.json()) >= 2

    # Platform analytics returns real counts & lists
    pa = client.get("/api/admin/analytics", headers=admin_h)
    assert pa.status_code == 200
    pa_json = pa.json()
    assert "trends" in pa_json and len(pa_json["trends"]) == 14
    assert "popular_templates" in pa_json
