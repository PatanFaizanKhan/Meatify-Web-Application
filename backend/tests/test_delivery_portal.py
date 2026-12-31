from datetime import datetime, timezone

from app.models import Address, Delivery, Order, User
from app.security import create_access_token, hash_password


def test_delivery_phone_login_authenticates_only_active_delivery_role(client, db_session, admin_headers):
    delivery = User(
        email="delivery-auth@example.com",
        password_hash=hash_password("DeliverySecurePass10!"),
        full_name="Delivery Partner",
        phone="+919876543210",
        role="delivery",
    )
    db_session.add(delivery)
    db_session.commit()

    assert client.post(
        "/api/v1/auth/delivery/login",
        json={"phone": "not-a-phone", "password": "DeliverySecurePass10!"},
    ).status_code == 422
    assert client.post(
        "/api/v1/auth/delivery/login",
        json={"phone": delivery.phone, "password": "IncorrectPassword10!"},
    ).status_code == 401

    login = client.post(
        "/api/v1/auth/delivery/login",
        json={"phone": delivery.phone, "password": "DeliverySecurePass10!"},
    )
    assert login.status_code == 200
    assert login.json()["user"]["role"] == "delivery"
    assert "password_hash" not in login.json()["user"]
    delivery_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    assert client.get("/api/v1/delivery/assignments", headers=delivery_headers).status_code == 200
    assert client.get("/api/v1/admin/dashboard", headers=delivery_headers).status_code == 403
    assert client.get("/api/v1/delivery/assignments", headers=admin_headers).status_code == 403

    customer = client.post(
        "/api/v1/auth/register",
        json={
            "email": "self-registered-delivery@example.com",
            "phone": "9876543210",
            "password": "CustomerSecurePass10!",
            "full_name": "Self Registered",
            "role": "delivery",
        },
    )
    assert customer.status_code == 201
    assert customer.json()["user"]["role"] == "customer"
    assert client.post(
        "/api/v1/auth/delivery/login",
        json={"phone": "9876543210", "password": "CustomerSecurePass10!"},
    ).status_code == 401


def test_delivery_partner_can_accept_and_complete_only_assigned_jobs(client, db_session):
    partner = User(
        email="delivery-portal@example.com",
        password_hash="unused",
        full_name="Delivery Partner",
        role="delivery",
    )
    other_partner = User(
        email="other-delivery@example.com",
        password_hash="unused",
        full_name="Other Delivery Partner",
        role="delivery",
    )
    customer = User(
        email="delivery-customer@example.com",
        password_hash="unused",
        full_name="Delivery Customer",
    )
    db_session.add_all([partner, other_partner, customer])
    db_session.flush()
    address = Address(
        user_id=customer.id,
        recipient_name=customer.full_name,
        phone="+919876543210",
        line1="12 Example Road",
        pincode="560038",
    )
    db_session.add(address)
    db_session.flush()
    now = datetime.now(timezone.utc)
    order = Order(
        order_number="DELIVERY-ACCEPT-1",
        user_id=customer.id,
        address_id=address.id,
        pincode="560038",
        delivery_recipient_name=customer.full_name,
        delivery_phone=address.phone,
        delivery_line1=address.line1,
        status="ready_for_pickup",
        payment_method="cod",
        payment_status="pending",
        subtotal_paise=28900,
        delivery_fee_paise=0,
        total_paise=28900,
        delivery_slot="Next available",
        created_at=now,
        updated_at=now,
    )
    db_session.add(order)
    db_session.flush()
    delivery = Delivery(
        order_id=order.id,
        partner_user_id=partner.id,
        status="assigned",
        assigned_at=now,
    )
    db_session.add(delivery)
    db_session.commit()
    delivery_id = delivery.id
    partner_token = create_access_token(partner)
    other_token = create_access_token(other_partner)

    partner_headers = {"Authorization": f"Bearer {partner_token}"}
    other_headers = {"Authorization": f"Bearer {other_token}"}
    assignments = client.get("/api/v1/delivery/assignments", headers=partner_headers)
    assert assignments.status_code == 200
    assert [item["id"] for item in assignments.json()] == [delivery_id]
    assert client.get("/api/v1/delivery/assignments", headers=other_headers).json() == []
    assert client.patch(
        f"/api/v1/delivery/assignments/{delivery_id}/status",
        headers=other_headers,
        json={"status": "accepted"},
    ).status_code == 404

    accepted = client.patch(
        f"/api/v1/delivery/assignments/{delivery_id}/status",
        headers=partner_headers,
        json={"status": "accepted"},
    )
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "accepted"
    assert accepted.json()["order"]["status"] == "ready_for_pickup"

    out_for_delivery = client.patch(
        f"/api/v1/delivery/assignments/{delivery_id}/status",
        headers=partner_headers,
        json={"status": "out_for_delivery"},
    )
    assert out_for_delivery.status_code == 200
    delivered = client.patch(
        f"/api/v1/delivery/assignments/{delivery_id}/status",
        headers=partner_headers,
        json={"status": "delivered", "cod_collected": True},
    )
    assert delivered.status_code == 200
    assert delivered.json()["order"]["payment_status"] == "paid"
