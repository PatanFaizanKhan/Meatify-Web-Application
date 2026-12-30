from sqlalchemy import select

from app.models import Order, User


def register_customer(client, email: str, phone: str = "9876543210") -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "phone": phone,
            "password": "CorrectHorse10!",
            "full_name": "Test Customer",
        },
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def create_address(client, headers: dict[str, str]) -> int:
    response = client.post(
        "/api/v1/auth/addresses",
        headers=headers,
        json={
            "label": "Home",
            "recipient_name": "Test Customer",
            "phone": "9876543210",
            "line1": "12 Market Road",
            "line2": "",
            "landmark": "",
            "pincode": "560038",
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_customer_can_update_profile_and_owned_address(client):
    headers = register_customer(client, "profile@example.com", "9876543210")
    address_id = create_address(client, headers)

    profile = client.patch(
        "/api/v1/auth/me",
        headers=headers,
        json={"full_name": "  Updated Customer  "},
    )
    address = client.patch(
        f"/api/v1/auth/addresses/{address_id}",
        headers=headers,
        json={
            "label": "Work",
            "recipient_name": "Updated Customer",
            "phone": "+919876543210",
            "line1": "88 Fresh Market",
            "line2": "Floor 2",
            "landmark": "Near park",
            "pincode": "560034",
        },
    )

    assert profile.status_code == 200
    assert profile.json()["full_name"] == "Updated Customer"
    assert address.status_code == 200
    assert address.json()["label"] == "Work"
    assert address.json()["pincode"] == "560034"
    assert client.get("/api/v1/auth/me", headers=headers).json()["full_name"] == "Updated Customer"


def test_customer_cannot_update_another_users_address(client):
    owner_headers = register_customer(client, "owner@example.com")
    other_headers = register_customer(client, "other@example.com", "9876543211")
    address_id = create_address(client, owner_headers)

    response = client.patch(
        f"/api/v1/auth/addresses/{address_id}",
        headers=other_headers,
        json={
            "label": "Work",
            "recipient_name": "Other Customer",
            "phone": "9876543211",
            "line1": "88 Fresh Market",
            "line2": "",
            "landmark": "",
            "pincode": "560034",
        },
    )

    assert response.status_code == 404


def test_customer_cannot_delete_an_address_linked_to_an_order(client, db_session):
    headers = register_customer(client, "address-order@example.com")
    address_id = create_address(client, headers)
    user = db_session.scalar(select(User).where(User.email == "address-order@example.com"))
    db_session.add(Order(
        order_number="MF-ADDRESS-ORDER",
        user_id=user.id,
        address_id=address_id,
        pincode="560038",
        payment_method="cod",
        subtotal_paise=10000,
        delivery_fee_paise=2500,
        total_paise=12500,
    ))
    db_session.commit()

    response = client.delete(f"/api/v1/auth/addresses/{address_id}", headers=headers)

    assert response.status_code == 409
    assert client.get("/api/v1/auth/addresses", headers=headers).json()[0]["id"] == address_id


def test_profile_name_requires_non_whitespace_characters(client):
    headers = register_customer(client, "blank-profile@example.com")

    response = client.patch(
        "/api/v1/auth/me",
        headers=headers,
        json={"full_name": "  "},
    )

    assert response.status_code == 422


def test_registration_requires_unique_phone_and_customer_login_supports_phone_and_email(client):
    registration = client.post(
        "/api/v1/auth/register",
        json={
            "email": "phone-login@example.com",
            "phone": "+919876543210",
            "password": "CorrectHorse10!",
            "full_name": "Phone Login",
        },
    )
    assert registration.status_code == 201
    assert registration.json()["user"]["phone"] == "+919876543210"

    login = client.post(
        "/api/v1/auth/login",
        json={"phone": "+919876543210", "password": "CorrectHorse10!"},
    )
    assert login.status_code == 200
    assert client.post(
        "/api/v1/auth/login",
        json={"email": "phone-login@example.com", "password": "CorrectHorse10!"},
    ).status_code == 200
    assert client.post(
        "/api/v1/auth/register",
        json={
            "email": "duplicate-phone@example.com",
            "phone": "+919876543210",
            "password": "CorrectHorse10!",
            "full_name": "Duplicate Phone",
        },
    ).status_code == 409
