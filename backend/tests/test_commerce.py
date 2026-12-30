def register_customer(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "cook@example.com",
            "phone": "+919876543210",
            "password": "CorrectHorseBattery9!",
            "full_name": "A Home Cook",
        },
    )
    assert response.status_code == 201
    return response.json()["access_token"]

def test_registration_login_and_protected_profile(client):
    assert client.get("/api/v1/auth/me").status_code == 401
    token = register_customer(client)
    headers = {"Authorization": f"Bearer {token}"}

    profile = client.get("/api/v1/auth/me", headers=headers)
    assert profile.status_code == 200
    assert profile.json()["email"] == "cook@example.com"
    assert profile.json()["phone"] == "+919876543210"
    assert "password_hash" not in profile.json()

    login = client.post(
        "/api/v1/auth/login",
        json={"phone": "+919876543210", "password": "CorrectHorseBattery9!"},
    )
    assert login.status_code == 200
    assert client.post(
        "/api/v1/auth/login",
        json={"phone": "+919876543210", "password": "wrong-password"},
    ).status_code == 401


def test_guest_cart_operations_require_authentication(client):
    assert client.get("/api/v1/cart").status_code == 401
    assert client.delete("/api/v1/cart").status_code == 401
    assert client.put(
        "/api/v1/cart/items/1",
        json={"quantity": 1},
    ).status_code == 401
    assert client.delete("/api/v1/cart/items/1").status_code == 401


def test_customer_can_clear_their_entire_cart(client):
    token = register_customer(client)
    headers = {"Authorization": f"Bearer {token}"}
    client.put("/api/v1/cart/items/1", headers=headers, json={"quantity": 2})

    response = client.delete("/api/v1/cart", headers=headers)

    assert response.status_code == 204
    assert client.get("/api/v1/cart", headers=headers).json() == {
        "items": [],
        "subtotal_paise": 0,
    }


def test_checkout_uses_server_prices_and_updates_inventory(client):
    token = register_customer(client)
    headers = {"Authorization": f"Bearer {token}"}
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
    address_id = address.json()["id"]

    cart = client.put(
        "/api/v1/cart/items/1",
        headers=headers,
        json={"quantity": 2},
    )
    assert cart.status_code == 200
    assert cart.json()["subtotal_paise"] == 57800

    checkout = client.post(
        "/api/v1/checkout",
        headers=headers,
        json={
            "address_id": address_id,
            "pincode": "560038",
            "payment_method": "cod",
            "delivery_slot": "Tomorrow morning",
        },
    )
    assert checkout.status_code == 201, checkout.text
    body = checkout.json()["order"]
    assert body["total_paise"] == 57800
    assert body["delivery_fee_paise"] == 0
    assert body["items"][0]["product_name"] == "Chicken Curry Cut"
    assert body["payment_status"] == "pending"
    assert body["delivery_recipient_name"] == "A Home Cook"
    assert body["delivery_phone"] == "+919876543210"
    assert body["delivery_line1"] == "12 Example Road"
    assert body["delivery_area_snapshot"] == "Indiranagar"
    assert body["estimated_delivery_minutes"] == 90
    assert client.get("/api/v1/cart", headers=headers).json()["items"] == []

    inventory = client.get("/api/v1/admin/inventory", headers=headers)
    assert inventory.status_code == 403


def test_checkout_replays_same_order_for_same_idempotency_key(client):
    token = register_customer(client)
    headers = {"Authorization": f"Bearer {token}"}
    address = client.post(
        "/api/v1/auth/addresses",
        headers=headers,
        json={
            "recipient_name": "A Home Cook",
            "phone": "+919876543210",
            "line1": "12 Example Road",
            "pincode": "560038",
        },
    ).json()
    client.put("/api/v1/cart/items/1", headers=headers, json={"quantity": 2})
    payload = {
        "address_id": address["id"],
        "pincode": "560038",
        "payment_method": "cod",
        "idempotency_key": "checkout-attempt-20261229-001",
    }

    first = client.post("/api/v1/checkout", headers=headers, json=payload)
    retry = client.post("/api/v1/checkout", headers=headers, json=payload)

    assert first.status_code == 201
    assert retry.status_code == 201
    assert retry.json()["order"]["id"] == first.json()["order"]["id"]
    assert len(client.get("/api/v1/orders", headers=headers).json()) == 1


def test_checkout_rejects_non_serviceable_location(client):
    token = register_customer(client)
    headers = {"Authorization": f"Bearer {token}"}
    address = client.post(
        "/api/v1/auth/addresses",
        headers=headers,
        json={
            "recipient_name": "A Home Cook",
            "phone": "+919876543210",
            "line1": "12 Example Road",
            "pincode": "560038",
        },
    ).json()
    client.put("/api/v1/cart/items/1", headers=headers, json={"quantity": 2})
    response = client.post(
        "/api/v1/checkout",
        headers=headers,
        json={
            "address_id": address["id"],
            "pincode": "999999",
            "payment_method": "cod",
        },
    )
    assert response.status_code == 422
    assert client.get("/api/v1/cart", headers=headers).json()["subtotal_paise"] == 57800


def test_checkout_rejects_inactive_area_but_allows_below_former_minimum(client):
    token = register_customer(client)
    headers = {"Authorization": f"Bearer {token}"}
    inactive_address = client.post(
        "/api/v1/auth/addresses",
        headers=headers,
        json={
            "recipient_name": "A Home Cook",
            "phone": "+919876543210",
            "line1": "12 Example Road",
            "pincode": "560999",
        },
    ).json()
    client.put("/api/v1/cart/items/1", headers=headers, json={"quantity": 1})
    inactive_checkout = client.post(
        "/api/v1/checkout",
        headers=headers,
        json={
            "address_id": inactive_address["id"],
            "pincode": "560999",
            "payment_method": "cod",
        },
    )
    assert inactive_checkout.status_code == 422
    assert client.get("/api/v1/cart", headers=headers).json()["subtotal_paise"] == 28900

    active_address = client.post(
        "/api/v1/auth/addresses",
        headers=headers,
        json={
            "recipient_name": "A Home Cook",
            "phone": "+919876543210",
            "line1": "12 Example Road",
            "pincode": "560038",
        },
    ).json()
    below_former_minimum = client.post(
        "/api/v1/checkout",
        headers=headers,
        json={
            "address_id": active_address["id"],
            "pincode": "560038",
            "payment_method": "cod",
        },
    )
    assert below_former_minimum.status_code == 201, below_former_minimum.text
    assert below_former_minimum.json()["order"]["subtotal_paise"] == 28900
    assert below_former_minimum.json()["order"]["delivery_fee_paise"] == 2500
    assert client.get("/api/v1/cart", headers=headers).json()["items"] == []


def test_checkout_failure_preserves_the_server_cart(client, db_session):
    from app.models import Inventory

    token = register_customer(client)
    headers = {"Authorization": f"Bearer {token}"}
    address = client.post(
        "/api/v1/auth/addresses",
        headers=headers,
        json={
            "recipient_name": "A Home Cook",
            "phone": "+919876543210",
            "line1": "12 Example Road",
            "pincode": "560038",
        },
    ).json()
    client.put("/api/v1/cart/items/1", headers=headers, json={"quantity": 2})
    inventory = db_session.query(Inventory).filter_by(product_id=1).one()
    inventory.on_hand = 0
    db_session.commit()

    response = client.post(
        "/api/v1/checkout",
        headers=headers,
        json={
            "address_id": address["id"],
            "pincode": "560038",
            "payment_method": "cod",
        },
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Not enough stock for Chicken Curry Cut"
    assert client.get("/api/v1/cart", headers=headers).json()["subtotal_paise"] == 57800


def test_checkout_uses_account_phone_for_delivery_contact(client):
    token = register_customer(client)
    headers = {"Authorization": f"Bearer {token}"}
    address = client.post(
        "/api/v1/auth/addresses",
        headers=headers,
        json={
            "recipient_name": "A Home Cook",
            "phone": "+919876543210",
            "line1": "12 Example Road",
            "pincode": "560038",
        },
    ).json()
    client.put("/api/v1/cart/items/1", headers=headers, json={"quantity": 2})

    response = client.post(
        "/api/v1/checkout",
        headers=headers,
        json={
            "address_id": address["id"],
            "pincode": "560038",
            "payment_method": "cod",
        },
    )

    assert response.status_code == 201
    assert response.json()["order"]["delivery_phone"] == "+919876543210"
    assert client.get("/api/v1/auth/me", headers=headers).json()["phone"] == "+919876543210"
