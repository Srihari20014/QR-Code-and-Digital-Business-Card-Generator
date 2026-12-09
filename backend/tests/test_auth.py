"""Tests for registration, email OTP, login, refresh rotation, logout, and password reset."""

from tests.conftest import register_and_login


def test_register_validation_and_login_flow(client):
    # Weak password rejected
    bad = client.post(
        "/api/auth/register",
        json={
            "full_name": "Weak User",
            "email": "weak@example.com",
            "password": "123",
            "confirm_password": "123",
        },
    )
    assert bad.status_code in (400, 422)

    # Full register -> verify OTP -> login
    auth_data, headers = register_and_login(client, email="bob@example.com")
    assert auth_data["user"]["email"] == "bob@example.com"

    # Duplicate email rejected
    dup = client.post(
        "/api/auth/register",
        json={
            "full_name": "Bob Clone",
            "email": "bob@example.com",
            "password": "StrongPass!1",
            "confirm_password": "StrongPass!1",
        },
    )
    assert dup.status_code == 409

    # /api/users/me works with access token
    me = client.get("/api/users/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["user"]["email"] == "bob@example.com"

    # Refresh token rotation revokes old refresh token
    old_refresh = auth_data["refresh_token"]
    ref = client.post("/api/auth/refresh", json={"refresh_token": old_refresh})
    assert ref.status_code == 200
    new_refresh = ref.json()["refresh_token"]
    assert new_refresh != old_refresh

    reused = client.post("/api/auth/refresh", json={"refresh_token": old_refresh})
    assert reused.status_code == 401

    # Logout revokes current refresh token
    out = client.post("/api/auth/logout", json={"refresh_token": new_refresh}, headers=headers)
    assert out.status_code == 200
    after_out = client.post("/api/auth/refresh", json={"refresh_token": new_refresh})
    assert after_out.status_code == 401


def test_password_reset_flow(client):
    register_and_login(client, email="resetme@example.com")
    fg = client.post("/api/auth/forgot-password", json={"email": "resetme@example.com"})
    assert fg.status_code == 200
    token = fg.json()["dev_reset_token"]
    assert token

    rp = client.post(
        "/api/auth/reset-password",
        json={"token": token, "new_password": "NewStrong!2", "confirm_password": "NewStrong!2"},
    )
    assert rp.status_code == 200

    old_login = client.post("/api/auth/login", json={"email": "resetme@example.com", "password": "StrongPass!1"})
    assert old_login.status_code == 401

    new_login = client.post("/api/auth/login", json={"email": "resetme@example.com", "password": "NewStrong!2"})
    assert new_login.status_code == 200
