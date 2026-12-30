from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

from sqlalchemy import select

from app.api import auth as auth_api
from app.models import PasswordResetToken, User
from app.security import hash_password


def _register_customer(client):
    return client.post(
        "/api/v1/auth/register",
        json={
            "email": "recovery@example.com",
            "phone": "9876543210",
            "password": "CorrectHorseBattery9!",
            "full_name": "Recovery Customer",
        },
    )


def test_password_reset_is_single_use_hashed_and_revokes_existing_sessions(
    client,
    db_session,
    monkeypatch,
):
    settings = SimpleNamespace(
        smtp_host="smtp.example.com",
        smtp_from_email="support@example.com",
        public_storefront_url="https://meatify.example.com",
    )
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(auth_api, "get_settings", lambda: settings)
    monkeypatch.setattr(
        auth_api,
        "_send_password_reset_email",
        lambda recipient, url: sent.append((recipient, url)),
    )
    session = _register_customer(client)
    old_headers = {"Authorization": f"Bearer {session.json()['access_token']}"}

    requested = client.post(
        "/api/v1/auth/password/reset/request",
        json={"email": "RECOVERY@example.com"},
    )

    assert requested.status_code == 202
    assert requested.json()["message"].startswith("If an active account")
    assert len(sent) == 1
    assert sent[0][0] == "recovery@example.com"
    token = parse_qs(urlparse(sent[0][1]).query)["token"][0]
    saved_token = db_session.scalar(select(PasswordResetToken))
    assert saved_token is not None
    assert saved_token.token_hash != token

    reset = client.post(
        "/api/v1/auth/password/reset/confirm",
        json={"token": token, "new_password": "NewCorrectHorse10!"},
    )

    assert reset.status_code == 200
    assert client.get("/api/v1/auth/me", headers=old_headers).status_code == 401
    new_headers = {"Authorization": f"Bearer {reset.json()['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=new_headers).status_code == 200
    assert client.post(
        "/api/v1/auth/password/reset/confirm",
        json={"token": token, "new_password": "AnotherCorrect11!"},
    ).status_code == 400
    assert client.post(
        "/api/v1/auth/login",
        json={"phone": "9876543210", "password": "CorrectHorseBattery9!"},
    ).status_code == 401
    assert client.post(
        "/api/v1/auth/login",
        json={"phone": "9876543210", "password": "NewCorrectHorse10!"},
    ).status_code == 200


def test_password_reset_request_avoids_account_enumeration(client, monkeypatch):
    monkeypatch.setattr(
        auth_api,
        "get_settings",
        lambda: SimpleNamespace(
            smtp_host="smtp.example.com",
            smtp_from_email="support@example.com",
            public_storefront_url="https://meatify.example.com",
        ),
    )
    send_email = []
    monkeypatch.setattr(
        auth_api,
        "_send_password_reset_email",
        lambda recipient, url: send_email.append((recipient, url)),
    )

    response = client.post(
        "/api/v1/auth/password/reset/request",
        json={"email": "unknown@example.com"},
    )

    assert response.status_code == 202
    assert response.json()["message"].startswith("If an active account")
    assert send_email == []


def test_admin_password_reset_uses_the_shared_single_use_flow(
    client,
    admin_headers,
    monkeypatch,
):
    settings = SimpleNamespace(
        smtp_host="smtp.example.com",
        smtp_from_email="support@example.com",
        public_storefront_url="https://meatify.example.com",
    )
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(auth_api, "get_settings", lambda: settings)
    monkeypatch.setattr(
        auth_api,
        "_send_password_reset_email",
        lambda recipient, url: sent.append((recipient, url)),
    )

    requested = client.post(
        "/api/v1/auth/password/reset/request",
        json={"email": "ADMIN@example.com"},
    )
    assert requested.status_code == 202
    assert len(sent) == 1
    assert sent[0][0] == "admin@example.com"
    token = parse_qs(urlparse(sent[0][1]).query)["token"][0]

    reset = client.post(
        "/api/v1/auth/password/reset/confirm",
        json={"token": token, "new_password": "NewAdminSecurePass10!"},
    )
    assert reset.status_code == 200
    assert reset.json()["user"]["role"] == "admin"
    assert client.get("/api/v1/admin/dashboard", headers=admin_headers).status_code == 401
    new_headers = {"Authorization": f"Bearer {reset.json()['access_token']}"}
    assert client.get("/api/v1/admin/dashboard", headers=new_headers).status_code == 200


def test_password_reset_requires_configured_email_delivery(client, monkeypatch):
    monkeypatch.setattr(
        auth_api,
        "get_settings",
        lambda: SimpleNamespace(smtp_host="", smtp_from_email=""),
    )

    response = client.post(
        "/api/v1/auth/password/reset/request",
        json={"email": "unknown@example.com"},
    )

    assert response.status_code == 503
    assert response.json()["detail"] == "Password recovery email is not configured"


def test_delivery_can_reset_password_through_the_verified_email_flow(
    client,
    db_session,
    monkeypatch,
):
    settings = SimpleNamespace(
        smtp_host="smtp.example.com",
        smtp_from_email="support@example.com",
        public_storefront_url="https://meatify.example.com",
    )
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(auth_api, "get_settings", lambda: settings)
    monkeypatch.setattr(
        auth_api,
        "_send_password_reset_email",
        lambda recipient, url: sent.append((recipient, url)),
    )
    db_session.add(User(
        email="delivery-recovery@example.com",
        phone="9988776644",
        password_hash=hash_password("OriginalDeliveryPass10!"),
        full_name="Delivery Recovery",
        role="delivery",
    ))
    db_session.commit()

    requested = client.post(
        "/api/v1/auth/password/reset/request",
        json={"email": "delivery-recovery@example.com"},
    )
    assert requested.status_code == 202
    assert len(sent) == 1
    token = parse_qs(urlparse(sent[0][1]).query)["token"][0]
    reset = client.post(
        "/api/v1/auth/password/reset/confirm",
        json={"token": token, "new_password": "NewDeliverySecure11!"},
    )
    assert reset.status_code == 200
    assert reset.json()["user"]["role"] == "delivery"
    assert client.post("/api/v1/auth/delivery/login", json={
        "phone": "9988776644",
        "password": "OriginalDeliveryPass10!",
    }).status_code == 401
    assert client.post("/api/v1/auth/delivery/login", json={
        "phone": "9988776644",
        "password": "NewDeliverySecure11!",
    }).status_code == 200
