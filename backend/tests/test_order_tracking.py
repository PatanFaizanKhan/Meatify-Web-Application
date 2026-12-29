def test_order_timeline_tracks_staff_updates_and_enforces_ownership(client, admin_headers):
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": "tracking@example.com",
            "phone": "9876543210",
            "password": "CorrectHorseBattery9!",
            "full_name": "Tracking Customer",
        },
    )
    customer_headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}
    address = client.post(
        "/api/v1/auth/addresses",
        headers=customer_headers,
        json={
            "recipient_name": "Tracking Customer",
            "phone": "+919876543210",
            "line1": "12 Example Road",
            "pincode": "560038",
        },
    ).json()
    client.put("/api/v1/cart/items/1", headers=customer_headers, json={"quantity": 2})
    checkout = client.post(
        "/api/v1/checkout",
        headers=customer_headers,
        json={
            "address_id": address["id"],
            "pincode": "560038",
            "payment_method": "cod",
        },
    )
    assert checkout.status_code == 201
    order_id = checkout.json()["order"]["id"]

    initial = client.get(f"/api/v1/orders/{order_id}/timeline", headers=customer_headers)
    assert initial.status_code == 200
    assert [entry["status"] for entry in initial.json()] == ["confirmed"]

    update = client.patch(
        f"/api/v1/admin/orders/{order_id}/status",
        headers=admin_headers,
        json={"status": "preparing", "note": "Order is being prepared"},
    )
    assert update.status_code == 200
    timeline = client.get(f"/api/v1/orders/{order_id}/timeline", headers=customer_headers)
    assert [entry["status"] for entry in timeline.json()] == ["confirmed", "preparing"]
    assert timeline.json()[-1]["note"] == "Order is being prepared"

    other = client.post(
        "/api/v1/auth/register",
        json={
            "email": "other-tracking@example.com",
            "phone": "9876543211",
            "password": "CorrectHorseBattery9!",
            "full_name": "Other Customer",
        },
    )
    other_headers = {"Authorization": f"Bearer {other.json()['access_token']}"}
    assert client.get(
        f"/api/v1/orders/{order_id}/timeline",
        headers=other_headers,
    ).status_code == 404
