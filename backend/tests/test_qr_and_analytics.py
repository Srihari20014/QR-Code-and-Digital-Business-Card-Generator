"""Tests for static/dynamic QR generation, redirects, expiry, pause, exports, and analytics."""

from datetime import datetime, timedelta, timezone

from tests.conftest import register_and_login


def test_qr_generation_dynamic_redirect_and_analytics(client):
    _, headers = register_and_login(client, email="qr.owner@example.com")

    # Reject unsafe javascript: URL (open redirect / XSS defense)
    unsafe = client.post(
        "/api/qr/generate",
        json={
            "name": "Bad QR",
            "qr_type": "url",
            "is_dynamic": True,
            "destination_url": "javascript:alert(1)",
        },
        headers=headers,
    )
    assert unsafe.status_code == 400

    # Create Dynamic URL QR
    res = client.post(
        "/api/qr/generate",
        json={
            "name": "Product Launch QR",
            "category": "Marketing",
            "qr_type": "url",
            "is_dynamic": True,
            "destination_url": "https://example.com/v1",
            "fg_color": "#111827",
            "bg_color": "#FFFFFF",
            "frame_style": "banner",
            "frame_label": "SCAN ME",
        },
        headers=headers,
    )
    assert res.status_code == 201, res.text
    qr = res.json()
    qr_id = qr["id"]
    slug = qr["slug"]

    # Downloads work in PNG, SVG, and PDF
    assert client.get(f"/api/qr/{qr_id}/download?fmt=png", headers=headers).status_code == 200
    assert client.get(f"/api/qr/{qr_id}/download?fmt=svg", headers=headers).status_code == 200
    assert client.get(f"/api/qr/{qr_id}/download?fmt=pdf", headers=headers).status_code == 200

    # Dynamic redirect records scan and redirects 302
    r1 = client.get(
        f"/r/{slug}",
        headers={"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)"},
        follow_redirects=False,
    )
    assert r1.status_code == 302
    assert r1.headers["location"] == "https://example.com/v1"

    # Update destination without regenerating QR
    upd = client.put(f"/api/qr/{qr_id}", json={"destination_url": "https://example.com/v2"}, headers=headers)
    assert upd.status_code == 200
    hist = client.get(f"/api/qr/{qr_id}/history", headers=headers)
    assert len(hist.json()) == 2

    r2 = client.get(f"/r/{slug}", headers={"User-Agent": "curl/8.0"}, follow_redirects=False)
    assert r2.status_code == 302
    assert r2.headers["location"] == "https://example.com/v2"

    # Pause QR -> returns 410 Gone
    assert client.post(f"/api/qr/{qr_id}/deactivate", headers=headers).status_code == 200
    paused_resp = client.get(f"/r/{slug}", follow_redirects=False)
    assert paused_resp.status_code == 410

    # Reactivate + set past expiration -> returns 410 Gone
    assert client.post(f"/api/qr/{qr_id}/activate", headers=headers).status_code == 200
    past = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    client.put(f"/api/qr/{qr_id}", json={"expires_at": past}, headers=headers)
    assert client.get(f"/r/{slug}", follow_redirects=False).status_code == 410

    # Analytics reflects 2 raw scans (1 iPhone human, 1 curl bot)
    ov = client.get("/api/analytics/overview?days=30", headers=headers).json()
    assert ov["total_scan_requests"] == 2
    assert ov["likely_human_scans"] == 1
    assert ov["estimated_unique_visitors"] == 1

    # Export CSV & PDF
    assert client.get("/api/analytics/export?fmt=csv", headers=headers).status_code == 200
    assert client.get("/api/analytics/export?fmt=pdf", headers=headers).status_code == 200
