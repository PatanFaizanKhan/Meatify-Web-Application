import app.admin_setup as admin_setup
from app.models import Order, Product, User
from app.security import hash_password, verify_password


def test_admin_creates_delivery_credentials_without_email_and_can_deactivate_account(
    client,
    admin_headers,
    db_session,
):
    phone = "9988776699"
    password = "DeliveryInitialPass10!"
    created = client.post(
        "/api/v1/admin/staff",
        headers=admin_headers,
        json={
            "full_name": "Phone-only Delivery",
            "password": password,
            "phone": phone,
            "role": "delivery",
        },
    )

    assert created.status_code == 201
    assert created.json()["role"] == "delivery"
    assert created.json()["phone"] == phone
    assert created.json()["must_change_password"] is True
    assert "password" not in created.json()
    assert created.json()["email"].endswith("@accounts.meatify.invalid")
    account = db_session.query(User).filter_by(phone=phone).one()
    assert account.password_hash != password
    assert verify_password(password, account.password_hash)

    login = client.post(
        "/api/v1/auth/delivery/login",
        json={"phone": phone, "password": password},
    )
    assert login.status_code == 200
    token_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    deactivated = client.patch(
        f"/api/v1/admin/staff/{account.id}",
        headers=admin_headers,
        json={"is_active": False},
    )
    assert deactivated.status_code == 200
    assert client.get("/api/v1/delivery/assignments", headers=token_headers).status_code == 401
    assert client.post(
        "/api/v1/auth/delivery/login",
        json={"phone": phone, "password": password},
    ).status_code == 401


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
            "phone": "9988776601",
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
        phone = "9988776602" if role == "delivery" else None
        created = client.post(
            "/api/v1/admin/staff",
            headers=admin_headers,
            json={
                "email": email,
                "full_name": f"Restricted {role.title()}",
                "password": "SecureTemporaryPass9!",
                "phone": phone,
                "role": role,
            },
        )
        assert created.status_code == 201

        if role == "staff":
            assert client.post(
                "/api/v1/auth/login",
                json={"email": email, "password": "SecureTemporaryPass9!"},
            ).status_code == 401
            continue

        login = client.post("/api/v1/auth/delivery/login", json={
            "phone": phone,
            "password": "SecureTemporaryPass9!",
        })
        assert login.status_code == 200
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
            "phone": "9988776603",
            "role": "admin",
        },
    )
    assert created.status_code == 201
    assert created.json()["must_change_password"] is True

    temporary_login = client.post("/api/v1/auth/admin/login", json={
        "phone": "9988776603",
        "password": "SecureTemporaryPass9!",
    })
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

    assert client.post("/api/v1/auth/admin/login", json={
        "phone": "9988776603",
        "password": "SecureTemporaryPass9!",
    }).status_code == 401
    assert client.post("/api/v1/auth/admin/login", json={
        "phone": "9988776603",
        "password": "MyNewStrongPass10!",
    }).status_code == 200
    assert client.post("/api/v1/auth/login", json={
        "email": "new-admin@example.com",
        "password": "MyNewStrongPass10!",
    }).status_code == 401


def test_admin_and_delivery_logins_are_phone_based_and_role_scoped(client, admin_headers):
    admin_phone = "9988776611"
    delivery_phone = "9988776622"
    for role, email, phone in (
        ("admin", "phone-admin@example.com", admin_phone),
        ("delivery", "phone-delivery@example.com", delivery_phone),
    ):
        created = client.post(
            "/api/v1/admin/staff",
            headers=admin_headers,
            json={
                "email": email,
                "full_name": f"{role.title()} Account",
                "password": "InitialSecurePass10!",
                "phone": phone,
                "role": role,
            },
        )
        assert created.status_code == 201
        assert "password_hash" not in created.json()

    admin_login = client.post("/api/v1/auth/admin/login", json={
        "phone": admin_phone,
        "password": "InitialSecurePass10!",
    })
    delivery_login = client.post("/api/v1/auth/delivery/login", json={
        "phone": delivery_phone,
        "password": "InitialSecurePass10!",
    })
    assert admin_login.status_code == 200
    assert admin_login.json()["user"]["role"] == "admin"
    assert delivery_login.status_code == 200
    assert delivery_login.json()["user"]["role"] == "delivery"

    assert client.post("/api/v1/auth/delivery/login", json={
        "phone": admin_phone,
        "password": "InitialSecurePass10!",
    }).status_code == 401
    assert client.post("/api/v1/auth/admin/login", json={
        "phone": delivery_phone,
        "password": "InitialSecurePass10!",
    }).status_code == 401
    assert client.post("/api/v1/auth/admin/login", json={
        "phone": admin_phone,
        "password": "WrongPassword10!",
    }).status_code == 401
    assert client.post("/api/v1/auth/login", json={
        "phone": admin_phone,
        "password": "InitialSecurePass10!",
    }).status_code == 401


def test_admin_login_serializes_generated_internal_email(client, db_session):
    phone = "9988776655"
    password = "InternalAdminPassword10!"
    internal_email = "initial-admin-9988776655@accounts.meatify.invalid"
    db_session.add(
        User(
            email=internal_email,
            password_hash=hash_password(password),
            full_name="Initial Admin",
            phone=phone,
            role="admin",
        )
    )
    db_session.commit()

    response = client.post(
        "/api/v1/auth/admin/login",
        json={"phone": phone, "password": password},
    )

    assert response.status_code == 200
    assert response.json()["user"]["phone"] == phone
    assert response.json()["user"]["email"] == internal_email


def test_initial_admin_phone_provisioning_logs_in_and_opens_dashboard_without_email(
    client,
    db_session,
    monkeypatch,
):
    phone = "9988776644"
    password = "InitialAdminPassword10!"
    admin = db_session.query(User).filter_by(role="admin").one()
    admin.password_hash = hash_password(password)
    db_session.commit()
    original_admin_email = admin.email
    original_password_hash = admin.password_hash

    customer = User(
        email="unchanged-customer@example.com",
        password_hash=hash_password("CustomerPassword10!"),
        full_name="Unchanged Customer",
        phone="9876543210",
        role="customer",
    )
    db_session.add(customer)
    db_session.commit()
    customer_snapshot = (
        customer.id,
        customer.email,
        customer.phone,
        customer.password_hash,
        customer.role,
    )
    product_snapshot = [
        (product.id, product.slug, product.name, product.price_paise)
        for product in db_session.query(Product).order_by(Product.id)
    ]
    order_count = db_session.query(Order).count()

    monkeypatch.setattr(admin_setup, "SessionLocal", client.app.state.test_session_factory)
    monkeypatch.delenv("MEATIFY_INITIAL_ADMIN_EMAIL", raising=False)
    monkeypatch.setenv("MEATIFY_INITIAL_ADMIN_PHONE", phone)
    monkeypatch.setenv("MEATIFY_INITIAL_ADMIN_PASSWORD", password)

    assert admin_setup.initialize_admin_account() == "phone_updated"
    provisioned_login = client.post(
        "/api/v1/auth/admin/login",
        json={"phone": phone, "password": password},
    )
    assert provisioned_login.status_code == 200
    assert provisioned_login.json()["user"]["role"] == "admin"
    dashboard = client.get(
        "/api/v1/admin/dashboard",
        headers={"Authorization": f"Bearer {provisioned_login.json()['access_token']}"},
    )
    assert dashboard.status_code == 200

    db_session.expire_all()
    admin = db_session.query(User).filter_by(role="admin").one()
    customer = db_session.query(User).filter_by(email="unchanged-customer@example.com").one()
    assert admin.email == original_admin_email
    assert admin.password_hash == original_password_hash
    assert admin.phone == phone
    assert (
        customer.id,
        customer.email,
        customer.phone,
        customer.password_hash,
        customer.role,
    ) == customer_snapshot
    assert [
        (product.id, product.slug, product.name, product.price_paise)
        for product in db_session.query(Product).order_by(Product.id)
    ] == product_snapshot
    assert db_session.query(Order).count() == order_count


def test_staff_phone_is_required_and_unique_for_portal_accounts(client, admin_headers):
    missing_phone = client.post(
        "/api/v1/admin/staff",
        headers=admin_headers,
        json={
            "email": "missing-phone@example.com",
            "full_name": "Missing Phone",
            "password": "SecureTemporaryPass9!",
            "role": "delivery",
        },
    )
    assert missing_phone.status_code == 422

    first = client.post(
        "/api/v1/admin/staff",
        headers=admin_headers,
        json={
            "email": "phone-owner@example.com",
            "full_name": "Phone Owner",
            "password": "SecureTemporaryPass9!",
            "phone": "9988776633",
            "role": "delivery",
        },
    )
    assert first.status_code == 201
    duplicate = client.post(
        "/api/v1/admin/staff",
        headers=admin_headers,
        json={
            "email": "duplicate-phone@example.com",
            "full_name": "Duplicate Phone",
            "password": "SecureTemporaryPass9!",
            "phone": "9988776633",
            "role": "delivery",
        },
    )
    assert duplicate.status_code == 409


def test_customer_email_and_phone_authentication_remain_available(client):
    registered = client.post("/api/v1/auth/register", json={
        "email": "customer-login@example.com",
        "phone": "9876543210",
        "password": "CorrectHorseBattery9!",
        "full_name": "Customer Login",
        "role": "admin",
    })
    assert registered.status_code == 201
    assert registered.json()["user"]["role"] == "customer"
    for credentials in (
        {"email": "customer-login@example.com", "password": "CorrectHorseBattery9!"},
        {"phone": "9876543210", "password": "CorrectHorseBattery9!"},
    ):
        assert client.post("/api/v1/auth/login", json=credentials).status_code == 200
