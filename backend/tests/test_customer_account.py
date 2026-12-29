def register_customer(client, email: str) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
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
    headers = register_customer(client, "profile@example.com")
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
    other_headers = register_customer(client, "other@example.com")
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


def test_profile_name_requires_non_whitespace_characters(client):
    headers = register_customer(client, "blank-profile@example.com")

    response = client.patch(
        "/api/v1/auth/me",
        headers=headers,
        json={"full_name": "  "},
    )

    assert response.status_code == 422
