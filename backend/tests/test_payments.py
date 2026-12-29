import base64
import hashlib
import hmac
import json
from types import SimpleNamespace

from sqlalchemy import select

from app import models
from app.api import commerce


KEY_ID = "rzp_test_id"
KEY_SECRET = "payment-test-secret"
WEBHOOK_SECRET = "webhook-test-secret"
PROVIDER_ORDER_ID = "order_test123"
PROVIDER_PAYMENT_ID = "pay_test123"


def configure_razorpay(monkeypatch):
    monkeypatch.setattr(
        commerce,
        "get_settings",
        lambda: SimpleNamespace(
            razorpay_key_id=KEY_ID,
            razorpay_key_secret=KEY_SECRET,
            razorpay_webhook_secret=WEBHOOK_SECRET,
        ),
    )
    monkeypatch.setattr(
        commerce,
        "_create_razorpay_order",
        lambda *args, **kwargs: PROVIDER_ORDER_ID,
    )


def create_online_order(client):
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": "payment@example.com",
            "password": "CorrectHorseBattery9!",
            "full_name": "A Home Cook",
            "phone": "+919876543210",
        },
    )
    assert registration.status_code == 201
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    address = client.post(
        "/api/v1/auth/addresses",
        headers=headers,
        json={
            "label": "Home",
            "recipient_name": "A Home Cook",
            "phone": "+919876543210",
            "line1": "12 Example Road",
            "pincode": "560038",
        },
    )
    assert address.status_code == 201
    client.put("/api/v1/cart/items/1", headers=headers, json={"quantity": 2})
    checkout = client.post(
        "/api/v1/checkout",
        headers=headers,
        json={
            "address_id": address.json()["id"],
            "pincode": "560038",
            "payment_method": "razorpay",
        },
    )
    assert checkout.status_code == 201, checkout.text
    assert checkout.json()["razorpay_order_id"] == PROVIDER_ORDER_ID
    return headers, checkout.json()["order"]["id"]


def payment_signature(order_id=PROVIDER_ORDER_ID, payment_id=PROVIDER_PAYMENT_ID):
    return hmac.new(
        KEY_SECRET.encode(),
        f"{order_id}|{payment_id}".encode(),
        hashlib.sha256,
    ).hexdigest()


def webhook_headers(payload, event_id):
    body = json.dumps(payload, separators=(",", ":")).encode()
    signature = hmac.new(WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()
    return body, {
        "X-Razorpay-Signature": signature,
        "X-Razorpay-Event-Id": event_id,
        "Content-Type": "application/json",
    }


def test_payment_verify_requires_provider_capture_and_is_idempotent(
    client,
    admin_headers,
    db_session,
    monkeypatch,
):
    configure_razorpay(monkeypatch)
    headers, order_id = create_online_order(client)
    assert client.post(
        f"/api/v1/orders/{order_id}/cancel",
        headers=headers,
    ).status_code == 409
    assert client.patch(
        f"/api/v1/admin/orders/{order_id}/status",
        headers=admin_headers,
        json={"status": "cancelled"},
    ).status_code == 409
    request_payload = {
        "razorpay_order_id": PROVIDER_ORDER_ID,
        "razorpay_payment_id": PROVIDER_PAYMENT_ID,
        "razorpay_signature": payment_signature(),
    }
    provider_payment = {
        "order_id": PROVIDER_ORDER_ID,
        "amount": 57800,
        "currency": "INR",
        "status": "authorized",
    }
    monkeypatch.setattr(commerce, "_fetch_razorpay_payment", lambda *args: provider_payment)

    pending = client.post("/api/v1/payments/verify", headers=headers, json=request_payload)
    assert pending.status_code == 409
    assert client.get("/api/v1/orders", headers=headers).json()[0]["payment_status"] == "pending"

    provider_payment["status"] = "captured"
    captured = client.post("/api/v1/payments/verify", headers=headers, json=request_payload)
    assert captured.status_code == 200
    assert captured.json() == {"status": "captured"}
    replay = client.post("/api/v1/payments/verify", headers=headers, json=request_payload)
    assert replay.status_code == 200
    assert client.get("/api/v1/orders", headers=headers).json()[0]["payment_status"] == "paid"

    transactions = db_session.scalars(
        select(models.PaymentTransaction).where(
            models.PaymentTransaction.event_type == "client_verification"
        )
    ).all()
    assert len(transactions) == 1
    assert transactions[0].payment_id
    assert transactions[0].provider_payment_id == PROVIDER_PAYMENT_ID
    assert transactions[0].amount_paise == 57800


def test_payment_verify_rejects_provider_order_or_amount_mismatch(client, monkeypatch):
    configure_razorpay(monkeypatch)
    headers, _ = create_online_order(client)
    monkeypatch.setattr(
        commerce,
        "_fetch_razorpay_payment",
        lambda *args: {
            "order_id": PROVIDER_ORDER_ID,
            "amount": 57801,
            "currency": "INR",
            "status": "captured",
        },
    )

    response = client.post(
        "/api/v1/payments/verify",
        headers=headers,
        json={
            "razorpay_order_id": PROVIDER_ORDER_ID,
            "razorpay_payment_id": PROVIDER_PAYMENT_ID,
            "razorpay_signature": payment_signature(),
        },
    )
    assert response.status_code == 409
    assert client.get("/api/v1/orders", headers=headers).json()[0]["payment_status"] == "pending"


def test_payment_verify_requires_owner_and_valid_signature(client, monkeypatch):
    configure_razorpay(monkeypatch)
    owner_headers, _ = create_online_order(client)
    other_registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": "other@example.com",
            "phone": "9876543211",
            "password": "CorrectHorseBattery9!",
            "full_name": "Another Customer",
        },
    )
    other_headers = {
        "Authorization": f"Bearer {other_registration.json()['access_token']}",
    }
    request_payload = {
        "razorpay_order_id": PROVIDER_ORDER_ID,
        "razorpay_payment_id": PROVIDER_PAYMENT_ID,
        "razorpay_signature": payment_signature(),
    }

    assert client.post(
        "/api/v1/payments/verify",
        headers=other_headers,
        json=request_payload,
    ).status_code == 404
    request_payload["razorpay_signature"] = "0" * 64
    assert client.post(
        "/api/v1/payments/verify",
        headers=owner_headers,
        json=request_payload,
    ).status_code == 400


def test_razorpay_http_helpers_use_server_credentials_and_validate_responses(monkeypatch):
    class ProviderResponse:
        def __init__(self, value):
            self.value = value

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def read(self):
            return json.dumps(self.value).encode()

    calls = []

    def fake_urlopen(request, timeout):
        assert request.get_header("Authorization") == (
            "Basic " + base64.b64encode(f"{KEY_ID}:{KEY_SECRET}".encode()).decode()
        )
        assert timeout == 10
        calls.append(request.get_method())
        if request.get_method() == "POST":
            assert request.full_url == "https://api.razorpay.com/v1/orders"
            body = json.loads(request.data)
            assert body["amount"] == 57800
            assert body["currency"] == "INR"
            return ProviderResponse({
                "id": PROVIDER_ORDER_ID,
                "amount": 57800,
                "currency": "INR",
            })
        assert request.full_url == f"https://api.razorpay.com/v1/payments/{PROVIDER_PAYMENT_ID}"
        return ProviderResponse({"id": PROVIDER_PAYMENT_ID, "status": "captured"})

    monkeypatch.setattr(commerce, "urlopen", fake_urlopen)
    created_order_id = commerce._create_razorpay_order(
        KEY_ID,
        KEY_SECRET,
        57800,
        "MFTEST123",
        12,
    )
    payment = commerce._fetch_razorpay_payment(KEY_ID, KEY_SECRET, PROVIDER_PAYMENT_ID)

    assert created_order_id == PROVIDER_ORDER_ID
    assert payment["status"] == "captured"
    assert calls == ["POST", "GET"]


def test_webhook_signatures_replays_and_failed_attempt_recovery(client, db_session, monkeypatch):
    configure_razorpay(monkeypatch)
    headers, _ = create_online_order(client)

    failed_event = {
        "event": "payment.failed",
        "payload": {
            "payment": {
                "entity": {
                    "order_id": PROVIDER_ORDER_ID,
                    "id": "pay_failed123",
                    "amount": 57800,
                    "currency": "INR",
                    "error_code": "PAYMENT_DECLINED",
                }
            }
        },
    }
    failed_body, failed_headers = webhook_headers(failed_event, "evt_failed123")
    failed = client.post("/api/v1/payments/webhook", content=failed_body, headers=failed_headers)
    assert failed.status_code == 200
    assert client.post(
        "/api/v1/payments/webhook",
        content=failed_body,
        headers=failed_headers,
    ).status_code == 200

    captured_event = {
        "event": "payment.captured",
        "payload": {
            "payment": {
                "entity": {
                    "order_id": PROVIDER_ORDER_ID,
                    "id": PROVIDER_PAYMENT_ID,
                    "amount": 57800,
                    "currency": "INR",
                }
            }
        },
    }
    captured_body, captured_headers = webhook_headers(captured_event, "evt_captured123")
    captured = client.post(
        "/api/v1/payments/webhook",
        content=captured_body,
        headers=captured_headers,
    )
    assert captured.status_code == 200
    assert client.post(
        "/api/v1/payments/webhook",
        content=captured_body,
        headers=captured_headers,
    ).status_code == 200

    transactions = db_session.scalars(
        select(models.PaymentTransaction).order_by(models.PaymentTransaction.id)
    ).all()
    assert [transaction.provider_event_id for transaction in transactions] == [
        "evt_failed123",
        "evt_captured123",
    ]
    assert [transaction.status for transaction in transactions] == ["failed", "captured"]
    assert client.get("/api/v1/orders", headers=headers).json()[0]["payment_status"] == "paid"

    invalid = client.post(
        "/api/v1/payments/webhook",
        content=captured_body,
        headers={"X-Razorpay-Signature": "invalid"},
    )
    assert invalid.status_code == 400
