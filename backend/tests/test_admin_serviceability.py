def test_admin_can_manage_and_filter_delivery_areas(client, admin_headers):
    payload = {
        "pincode": "560001",
        "area": "Central Bengaluru",
        "city": "Bengaluru",
        "state": "Karnataka",
        "is_serviceable": True,
        "delivery_fee_paise": 3500,
        "free_delivery_threshold_paise": 75000,
        "estimated_delivery_minutes": 120,
    }
    created = client.put(
        "/api/v1/admin/pincodes/560001",
        headers=admin_headers,
        json=payload,
    )
    assert created.status_code == 200
    assert created.json() == payload

    searched = client.get(
        "/api/v1/admin/pincodes",
        headers=admin_headers,
        params={"q": "Central", "is_serviceable": True},
    )
    assert [row["pincode"] for row in searched.json()] == ["560001"]

    payload["is_serviceable"] = False
    updated = client.put(
        "/api/v1/admin/pincodes/560001",
        headers=admin_headers,
        json=payload,
    )
    assert updated.status_code == 200
    assert client.get("/api/v1/serviceability/560001").json()["serviceable"] is False

    inactive = client.get(
        "/api/v1/admin/pincodes",
        headers=admin_headers,
        params={"is_serviceable": False},
    )
    assert {row["pincode"] for row in inactive.json()} == {"560001", "560999"}

    deleted = client.delete("/api/v1/admin/pincodes/560001", headers=admin_headers)
    assert deleted.status_code == 204
    assert client.get("/api/v1/serviceability/560001").json()["serviceable"] is False


def test_customer_cannot_manage_delivery_areas(client):
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": "customer@example.com",
            "phone": "9876543210",
            "password": "CorrectHorseBattery9!",
            "full_name": "A Home Cook",
        },
    )
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}

    assert client.get("/api/v1/admin/pincodes", headers=headers).status_code == 403
    assert client.put(
        "/api/v1/admin/pincodes/560001",
        headers=headers,
        json={
            "pincode": "560001",
            "area": "Central Bengaluru",
        },
    ).status_code == 403
    assert client.delete("/api/v1/admin/pincodes/560001", headers=headers).status_code == 403


def test_admin_cannot_delete_area_with_order_history(client, admin_headers):
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": "order@example.com",
            "phone": "9876543211",
            "password": "CorrectHorseBattery9!",
            "full_name": "A Home Cook",
        },
    )
    customer_headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    address = client.post(
        "/api/v1/auth/addresses",
        headers=customer_headers,
        json={
            "recipient_name": "A Home Cook",
            "phone": "+919876543210",
            "line1": "12 Example Road",
            "pincode": "560038",
        },
    ).json()
    client.put("/api/v1/cart/items/1", headers=customer_headers, json={"quantity": 2})
    order = client.post(
        "/api/v1/checkout",
        headers=customer_headers,
        json={
            "address_id": address["id"],
            "pincode": "560038",
            "payment_method": "cod",
        },
    )
    assert order.status_code == 201

    response = client.delete("/api/v1/admin/pincodes/560038", headers=admin_headers)
    assert response.status_code == 409
    assert client.get("/api/v1/serviceability/560038").json()["serviceable"] is True
