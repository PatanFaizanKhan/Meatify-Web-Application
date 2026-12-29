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
            "phone": "9876543210",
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


def test_staff_and_delivery_cannot_access_admin_apis(client, admin_headers):
    for role in ("staff", "delivery"):
        email = f"restricted-{role}@example.com"
        created = client.post(
            "/api/v1/admin/staff",
            headers=admin_headers,
            json={
                "email": email,
                "full_name": f"Restricted {role.title()}",
                "password": "SecureTemporaryPass9!",
                "role": role,
            },
        )
        assert created.status_code == 201

        login = client.post(
            "/api/v1/auth/login",
            json={"email": email, "password": "SecureTemporaryPass9!"},
        )
        temporary_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        changed = client.post(
            "/api/v1/auth/password/change",
            headers=temporary_headers,
            json={
                "current_password": "SecureTemporaryPass9!",
                "new_password": "NewStaffSecurePass10!",
            },
        )
        non_admin_headers = {"Authorization": f"Bearer {changed.json()['access_token']}"}

        for path in (
            "/api/v1/admin/dashboard",
            "/api/v1/admin/orders",
            "/api/v1/admin/customers",
            "/api/v1/admin/staff",
            "/api/v1/admin/reports/sales",
        ):
            assert client.get(path, headers=non_admin_headers).status_code == 403


def test_temporary_staff_password_requires_change_before_portal_access(client, admin_headers):
    created = client.post(
        "/api/v1/admin/staff",
        headers=admin_headers,
        json={
            "email": "new-admin@example.com",
            "full_name": "New Admin",
            "password": "SecureTemporaryPass9!",
            "role": "admin",
        },
    )
    assert created.status_code == 201
    assert created.json()["must_change_password"] is True

    temporary_login = client.post(
        "/api/v1/auth/login",
        json={
            "email": "new-admin@example.com",
            "password": "SecureTemporaryPass9!",
        },
    )
    assert temporary_login.status_code == 200
    temporary_headers = {
        "Authorization": f"Bearer {temporary_login.json()['access_token']}",
    }
    assert client.get(
        "/api/v1/admin/dashboard",
        headers=temporary_headers,
    ).status_code == 403

    changed = client.post(
        "/api/v1/auth/password/change",
        headers=temporary_headers,
        json={
            "current_password": "SecureTemporaryPass9!",
            "new_password": "MyNewStrongPass10!",
        },
    )
    assert changed.status_code == 200
    assert changed.json()["user"]["must_change_password"] is False
    new_headers = {"Authorization": f"Bearer {changed.json()['access_token']}"}
    assert client.get("/api/v1/admin/dashboard", headers=new_headers).status_code == 200
    assert client.get("/api/v1/admin/dashboard", headers=temporary_headers).status_code == 401

    assert client.post(
        "/api/v1/auth/login",
        json={
            "email": "new-admin@example.com",
            "password": "SecureTemporaryPass9!",
        },
    ).status_code == 401
    assert client.post(
        "/api/v1/auth/login",
        json={
            "email": "new-admin@example.com",
            "password": "MyNewStrongPass10!",
        },
    ).status_code == 200
