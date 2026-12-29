from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.models import Coupon, CouponRedemption


def register_customer(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "coupon-customer@example.com",
            "phone": "9876543210",
            "password": "CorrectHorseBattery9!",
            "full_name": "Coupon Customer",
        },
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def prepare_checkout(client, headers, quantity=2):
    address = client.post(
        "/api/v1/auth/addresses",
        headers=headers,
        json={
            "recipient_name": "Coupon Customer",
            "phone": "+919876543210",
            "line1": "12 Example Road",
            "pincode": "560038",
        },
    )
    assert address.status_code == 201
    cart = client.put(
        "/api/v1/cart/items/1",
        headers=headers,
        json={"quantity": quantity},
    )
    assert cart.status_code == 200
    return address.json()["id"]


def create_coupon(client, admin_headers, **overrides):
    payload = {
        "code": "SAVE10",
        "description": "Ten percent off",
        "discount_type": "percentage",
        "discount_value": 10,
        "max_discount_paise": 4000,
        "minimum_order_paise": 50000,
        "starts_at": None,
        "expires_at": None,
        "usage_limit": 1,
        "is_active": True,
    }
    payload.update(overrides)
    response = client.post("/api/v1/admin/coupons", headers=admin_headers, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def test_public_offers_contains_only_active_unexpired_unused_coupons(client, db_session):
    now = datetime.now(timezone.utc)
    db_session.add_all([
        Coupon(
            code="LIVE10",
            description="Ten percent off",
            discount_type="percentage",
            discount_value=10,
            starts_at=now - timedelta(hours=1),
            expires_at=now + timedelta(days=1),
            usage_limit=5,
            usage_count=1,
        ),
        Coupon(
            code="FUTURE10",
            discount_type="percentage",
            discount_value=10,
            starts_at=now + timedelta(days=1),
        ),
        Coupon(
            code="EXPIRED10",
            discount_type="percentage",
            discount_value=10,
            expires_at=now - timedelta(minutes=1),
        ),
        Coupon(
            code="USED10",
            discount_type="percentage",
            discount_value=10,
            usage_limit=1,
            usage_count=1,
        ),
        Coupon(
            code="DISABLED10",
            discount_type="percentage",
            discount_value=10,
            is_active=False,
        ),
    ])
    db_session.commit()

    response = client.get("/api/v1/offers")

    assert response.status_code == 200
    assert [offer["code"] for offer in response.json()] == ["LIVE10"]
    assert response.json()[0]["description"] == "Ten percent off"
    assert "usage_count" not in response.json()[0]


def test_admin_coupon_crud_normalizes_and_validates_codes(client, admin_headers):
    assert client.get("/api/v1/admin/coupons").status_code == 401
    assert client.get("/api/v1/admin/coupons", headers=admin_headers).status_code == 200

    created = create_coupon(client, admin_headers, code="  save10  ")
    assert created["code"] == "SAVE10"
    assert created["usage_count"] == 0

    duplicate = client.post(
        "/api/v1/admin/coupons",
        headers=admin_headers,
        json={
            "code": "save10",
            "discount_type": "fixed",
            "discount_value": 100,
        },
    )
    assert duplicate.status_code == 409

    invalid_percentage = client.post(
        "/api/v1/admin/coupons",
        headers=admin_headers,
        json={
            "code": "TOOBIG",
            "discount_type": "percentage",
            "discount_value": 101,
        },
    )
    assert invalid_percentage.status_code == 422

    updated = client.patch(
        f"/api/v1/admin/coupons/{created['id']}",
        headers=admin_headers,
        json={
            "code": "save10",
            "description": "Changed offer",
            "discount_type": "fixed",
            "discount_value": 2000,
            "max_discount_paise": None,
            "minimum_order_paise": 0,
            "starts_at": None,
            "expires_at": None,
            "usage_limit": 0,
            "is_active": False,
        },
    )
    assert updated.status_code == 200
    assert updated.json()["code"] == "SAVE10"
    assert updated.json()["discount_type"] == "fixed"
    assert updated.json()["is_active"] is False
    assert client.delete(
        f"/api/v1/admin/coupons/{created['id']}",
        headers=admin_headers,
    ).status_code == 204


def test_coupon_is_revalidated_and_redeemed_atomically_with_cod_order(
    client,
    admin_headers,
    db_session,
):
    coupon_data = create_coupon(client, admin_headers)
    headers = register_customer(client)
    address_id = prepare_checkout(client, headers)

    preview = client.post(
        "/api/v1/checkout/coupon",
        headers=headers,
        json={"code": " save10 "},
    )
    assert preview.status_code == 200, preview.text
    assert preview.json()["code"] == "SAVE10"
    assert preview.json()["subtotal_paise"] == 57800
    assert preview.json()["discount_paise"] == 4000

    coupon = db_session.get(Coupon, coupon_data["id"])
    assert coupon is not None
    assert coupon.usage_count == 0
    payload = {
        "address_id": address_id,
        "pincode": "560038",
        "payment_method": "cod",
        "coupon_code": "save10",
        "idempotency_key": "coupon-checkout-attempt-01",
    }
    order_response = client.post("/api/v1/checkout", headers=headers, json=payload)
    assert order_response.status_code == 201, order_response.text
    order = order_response.json()["order"]
    assert order["payment_method"] == "cod"
    assert order["discount_paise"] == 4000
    assert order["total_paise"] == 53800

    replay = client.post("/api/v1/checkout", headers=headers, json=payload)
    assert replay.status_code == 201
    assert replay.json()["order"]["id"] == order["id"]
    db_session.refresh(coupon)
    assert coupon.usage_count == 1
    assert db_session.scalar(
        select(CouponRedemption).where(CouponRedemption.order_id == order["id"])
    ).discount_paise == 4000

    assert client.put(
        "/api/v1/cart/items/1",
        headers=headers,
        json={"quantity": 1},
    ).status_code == 200
    exhausted = client.post(
        "/api/v1/checkout/coupon",
        headers=headers,
        json={"code": "SAVE10"},
    )
    assert exhausted.status_code == 409


def test_coupon_validation_handles_fixed_discounts_and_date_and_minimum_rules(
    client,
    admin_headers,
):
    headers = register_customer(client)
    prepare_checkout(client, headers, quantity=1)
    create_coupon(
        client,
        admin_headers,
        code="FIXED",
        discount_type="fixed",
        discount_value=50000,
        minimum_order_paise=20000,
        usage_limit=None,
    )
    fixed = client.post(
        "/api/v1/checkout/coupon",
        headers=headers,
        json={"code": "fixed"},
    )
    assert fixed.status_code == 200
    assert fixed.json()["discount_paise"] == 28900

    create_coupon(
        client,
        admin_headers,
        code="MINIMUM",
        discount_type="fixed",
        discount_value=100,
        minimum_order_paise=30000,
        usage_limit=None,
    )
    below_minimum = client.post(
        "/api/v1/checkout/coupon",
        headers=headers,
        json={"code": "MINIMUM"},
    )
    assert below_minimum.status_code == 422

    create_coupon(
        client,
        admin_headers,
        code="EXPIRED",
        discount_type="percentage",
        discount_value=10,
        expires_at=(datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat(),
    )
    expired = client.post(
        "/api/v1/checkout/coupon",
        headers=headers,
        json={"code": "EXPIRED"},
    )
    assert expired.status_code == 422


def test_failed_order_does_not_consume_coupon_usage(client, admin_headers, db_session):
    from app.models import Inventory

    coupon_data = create_coupon(client, admin_headers)
    headers = register_customer(client)
    address_id = prepare_checkout(client, headers)
    inventory = db_session.scalar(select(Inventory).where(Inventory.product_id == 1))
    assert inventory is not None
    inventory.on_hand = 0
    db_session.commit()

    failed = client.post(
        "/api/v1/checkout",
        headers=headers,
        json={
            "address_id": address_id,
            "pincode": "560038",
            "payment_method": "cod",
            "coupon_code": "SAVE10",
        },
    )
    assert failed.status_code == 409
    coupon = db_session.get(Coupon, coupon_data["id"])
    assert coupon is not None
    assert coupon.usage_count == 0
    assert db_session.scalar(
        select(CouponRedemption).where(CouponRedemption.coupon_id == coupon.id)
    ) is None
