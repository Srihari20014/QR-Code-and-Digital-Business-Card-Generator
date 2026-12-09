"""Tests for business card CRUD, ownership isolation, privacy filters, vCard, and public access."""

from tests.conftest import register_and_login


def test_business_card_ownership_and_public_portal(client):
    _, alice_h = register_and_login(client, email="alice.card@example.com", full_name="Alice Card")
    _, bob_h = register_and_login(client, email="bob.card@example.com", full_name="Bob Card")

    # Alice creates a published card hiding her phone number
    created = client.post(
        "/api/cards",
        json={
            "title": "Alice Founder Card",
            "full_name": "Alice Card",
            "designation": "Founder",
            "company": "Cobalt Studio",
            "mobile_number": "+15559990000",
            "email": "alice.public@example.com",
            "status": "published",
            "visibility": "public",
            "hide_phone": True,
            "social_links": [{"platform": "GitHub", "url": "https://github.com/alice"}],
        },
        headers=alice_h,
    )
    assert created.status_code == 201, created.text
    card = created.json()
    card_id = card["id"]
    slug = card["slug"]

    # Bob cannot read, edit, or delete Alice's card
    assert client.get(f"/api/cards/{card_id}", headers=bob_h).status_code == 403
    assert client.put(f"/api/cards/{card_id}", json={"title": "Hacked"}, headers=bob_h).status_code == 403
    assert client.delete(f"/api/cards/{card_id}", headers=bob_h).status_code == 403

    # Alice updates her card and creates revision v2
    upd = client.put(f"/api/cards/{card_id}", json={"designation": "CEO & Founder"}, headers=alice_h)
    assert upd.status_code == 200
    assert upd.json()["version"] == 2

    revs = client.get(f"/api/cards/{card_id}/revisions", headers=alice_h)
    assert revs.status_code == 200
    assert len(revs.json()) == 2

    # Public visitor fetches card without login; hidden phone must NOT be exposed
    pub = client.get(f"/api/public/cards/{slug}")
    assert pub.status_code == 200
    pub_json = pub.json()
    assert pub_json["mobile_number"] is None
    assert pub_json["email"] == "alice.public@example.com"

    # Standalone mobile HTML card works
    html_res = client.get(f"/c/{slug}")
    assert html_res.status_code == 200
    assert "Alice Card" in html_res.text

    # vCard .vcf download works and respects hide_phone
    vcf = client.get(f"/api/public/cards/{slug}/vcard")
    assert vcf.status_code == 200
    assert "BEGIN:VCARD" in vcf.text
    assert "+15559990000" not in vcf.text
