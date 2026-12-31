from datetime import datetime, timezone

from app.models import Address, Delivery, Order, User
from app.security import create_access_token, hash_password


def test_admin_can_assign_reassign_and_verify_orders_in_the_selected_delivery_dashboard(
    client,
    admin_headers,
    db_session,
):
    partners = []
    for phone, name in (("9988776671", "First Delivery"), ("9988776672", "Second Delivery")):
        created = client.post(
            "/api/v1/admin/staff",
            headers=admin_headers,
            json={
                "full_name": name,
                "password": "DeliverySecurePass10!",
                "phone": phone,
                "role": "delivery",
            },
        )
        assert created.status_code == 201
        partners.append(created.json())

    customer = User(
        email="assignment-customer@example.com",
        password_hash="unused",
        full_name="Assignment Customer",
        role="customer",
    )
    db_session.add(customer)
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
        order_number="DELIVERY-ASSIGN-1",
        user_id=customer.id,
        address_id=address.id,
        pincode="560038",
        delivery_recipient_name=customer.full_name,
        delivery_phone=address.phone,
        delivery_line1=address.line1,
        status="confirmed",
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
    db_session.commit()
    order_id = order.id

    first_assignment = client.post(
        f"/api/v1/admin/orders/{order_id}/assign-delivery",
        headers=admin_headers,
        json={"partner_user_id": partners[0]["id"]},
    )
    assert first_assignment.status_code == 200
    assignments = client.get("/api/v1/admin/orders", headers=admin_headers)
    listed_order = next(item for item in assignments.json() if item["id"] == order_id)
    assert listed_order["delivery_partner_id"] == partners[0]["id"]
    assert listed_order["delivery_partner_name"] == "First Delivery"
    assert listed_order["delivery_partner_phone"] == "9988776671"

    delivery_headers = []
    for phone in ("9988776671", "9988776672"):
        login = client.post(
            "/api/v1/auth/delivery/login",
            json={"phone": phone, "password": "DeliverySecurePass10!"},
        )
        changed = client.post(
            "/api/v1/auth/password/change",
            headers={"Authorization": f"Bearer {login.json()['access_token']}"},
            json={
                "current_password": "DeliverySecurePass10!",
                "new_password": "ChangedDeliverySecurePass11!",
            },
        )
        assert changed.status_code == 200
        delivery_headers.append({"Authorization": f"Bearer {changed.json()['access_token']}"})
    first_headers, second_headers = delivery_headers
    assert [item["order"]["id"] for item in client.get(
        "/api/v1/delivery/assignments",
        headers=first_headers,
    ).json()] == [order_id]
    assert client.get("/api/v1/delivery/assignments", headers=second_headers).json() == []

    reassigned = client.post(
        f"/api/v1/admin/orders/{order_id}/assign-delivery",
        headers=admin_headers,
        json={"partner_user_id": partners[1]["id"]},
    )
    assert reassigned.status_code == 200
    assert client.get("/api/v1/delivery/assignments", headers=first_headers).json() == []
    assert [item["order"]["id"] for item in client.get(
        "/api/v1/delivery/assignments",
        headers=second_headers,
    ).json()] == [order_id]
    updated_order = next(
        item for item in client.get("/api/v1/admin/orders", headers=admin_headers).json()
        if item["id"] == order_id
    )
    assert updated_order["delivery_partner_name"] == "Second Delivery"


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
        status="confirmed",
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
    assert accepted.json()["order"]["status"] == "confirmed"

    customer_headers = {"Authorization": f"Bearer {create_access_token(customer)}"}
    assert client.patch(
        f"/api/v1/delivery/assignments/{delivery_id}/status",
        headers=partner_headers,
        json={"status": "out_for_delivery"},
    ).status_code == 409
    assert client.patch(
        f"/api/v1/admin/orders/{order.id}/status",
        headers=partner_headers,
        json={"status": "preparing"},
    ).status_code == 403
    admin_headers = {"Authorization": f"Bearer {client.app.state.admin_access_token}"}
    preparing = client.patch(
        f"/api/v1/admin/orders/{order.id}/status",
        headers=admin_headers,
        json={"status": "preparing"},
    )
    assert preparing.status_code == 200
    assert preparing.json()["status"] == "preparing"
    assert client.get("/api/v1/orders", headers=customer_headers).json()[0]["status"] == "preparing"
    assert client.get("/api/v1/delivery/assignments", headers=partner_headers).json()[0]["order"]["status"] == "preparing"
    assert client.patch(
        f"/api/v1/delivery/assignments/{delivery_id}/status",
        headers=partner_headers,
        json={"status": "picked_up"},
    ).status_code == 409

    ready = client.patch(
        f"/api/v1/admin/orders/{order.id}/status",
        headers=admin_headers,
        json={"status": "ready_for_pickup"},
    )
    assert ready.status_code == 200
    assert ready.json()["status"] == "ready_for_pickup"
    assert client.get("/api/v1/delivery/assignments", headers=partner_headers).json()[0]["order"]["status"] == "ready_for_pickup"
    assert client.get("/api/v1/orders", headers=customer_headers).json()[0]["status"] == "ready_for_pickup"
    assert client.patch(
        f"/api/v1/admin/orders/{order.id}/status",
        headers=admin_headers,
        json={"status": "out_for_delivery"},
    ).status_code == 409

    picked_up = client.patch(
        f"/api/v1/delivery/assignments/{delivery_id}/status",
        headers=partner_headers,
        json={"status": "picked_up"},
    )
    assert picked_up.status_code == 200
    assert picked_up.json()["order"]["status"] == "picked_up"
    assert client.get("/api/v1/orders", headers=customer_headers).json()[0]["status"] == "picked_up"
    assert client.patch(
        f"/api/v1/delivery/assignments/{delivery_id}/status",
        headers=partner_headers,
        json={"status": "delivered", "cod_collected": True},
    ).status_code == 409

    out_for_delivery = client.patch(
        f"/api/v1/delivery/assignments/{delivery_id}/status",
        headers=partner_headers,
        json={"status": "out_for_delivery"},
    )
    assert out_for_delivery.status_code == 200
    assert out_for_delivery.json()["order"]["status"] == "out_for_delivery"
    assert client.get("/api/v1/orders", headers=customer_headers).json()[0]["status"] == "out_for_delivery"
    delivered = client.patch(
        f"/api/v1/delivery/assignments/{delivery_id}/status",
        headers=partner_headers,
        json={"status": "delivered", "cod_collected": True},
    )
    assert delivered.status_code == 200
    assert delivered.json()["order"]["status"] == "delivered"
    assert client.get("/api/v1/orders", headers=customer_headers).json()[0]["status"] == "delivered"
    assert delivered.json()["order"]["payment_status"] == "paid"
