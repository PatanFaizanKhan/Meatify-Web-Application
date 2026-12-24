def test_admin_can_create_and_list_operations_and_delivery_accounts(client, admin_headers):
    staff = client.post(
        "/api/v1/admin/staff",
        headers=admin_headers,
        json={
            "email": "ops@example.com",
            "full_name": "Operations Staff",
            "password": "SecureTemporaryPass9!",
            "role": "staff",
        },
    )
    partner = client.post(
        "/api/v1/admin/staff",
        headers=admin_headers,
        json={
            "email": "delivery@example.com",
            "full_name": "Delivery Partner",
            "password": "SecureTemporaryPass8!",
            "phone": "+919876543210",
            "role": "delivery",
        },
    )

    assert staff.status_code == 201
    assert partner.status_code == 201
    assert "password" not in staff.json()
    members = client.get("/api/v1/admin/staff", headers=admin_headers)
    assert members.status_code == 200
    assert [(member["role"], member["email"]) for member in members.json()] == [
        ("delivery", "delivery@example.com"),
        ("staff", "ops@example.com"),
    ]


def test_non_admin_cannot_list_or_create_team_accounts(client):
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": "customer@example.com",
            "password": "CorrectHorseBattery9!",
            "full_name": "A Home Cook",
        },
    )
    headers = {"Authorization": f"Bearer {registration.json()['access_token']}"}

    assert client.get("/api/v1/admin/staff", headers=headers).status_code == 403
    response = client.post(
        "/api/v1/admin/staff",
        headers=headers,
        json={
            "email": "staff@example.com",
            "full_name": "New Staff",
            "password": "SecureTemporaryPass9!",
            "role": "staff",
        },
    )
    assert response.status_code == 403
