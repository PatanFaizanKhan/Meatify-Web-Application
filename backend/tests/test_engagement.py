from datetime import datetime

from app.models import Coupon, Inventory, Product


def register_customer(client, email="engagement@example.com", phone="9876543210"):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "phone": phone,
            "password": "CorrectHorseBattery9!",
            "full_name": "Engagement Customer",
        },
    )
    assert response.status_code == 201
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def place_order(client, headers, product_quantities):
    address = client.post(
        "/api/v1/auth/addresses",
        headers=headers,
        json={
            "recipient_name": "Engagement Customer",
            "phone": "+919876543210",
            "line1": "12 Example Road",
            "pincode": "560038",
        },
    )
    assert address.status_code == 201
    for product_id, quantity in product_quantities.items():
        response = client.put(
            f"/api/v1/cart/items/{product_id}",
            headers=headers,
            json={"quantity": quantity},
        )
        assert response.status_code == 200
    response = client.post(
        "/api/v1/checkout",
        headers=headers,
        json={
            "address_id": address.json()["id"],
            "pincode": "560038",
            "payment_method": "cod",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["order"]


def deliver_order(client, admin_headers, order_id):
    for next_status in ("preparing", "ready_for_pickup", "out_for_delivery", "delivered"):
        response = client.patch(
            f"/api/v1/admin/orders/{order_id}/status",
            headers=admin_headers,
            json={"status": next_status},
        )
        assert response.status_code == 200, response.text


def test_wishlist_is_customer_scoped_persistent_and_idempotent(client):
    customer_headers = register_customer(client)
    other_headers = register_customer(
        client,
        email="wishlist-other@example.com",
        phone="9876543211",
    )

    assert client.get("/api/v1/wishlist").status_code == 401
    first_add = client.put("/api/v1/wishlist/items/1", headers=customer_headers)
    second_add = client.put("/api/v1/wishlist/items/1", headers=customer_headers)
    assert first_add.status_code == 200
    assert second_add.status_code == 200
    assert first_add.json()["id"] == 1
    assert [item["id"] for item in client.get(
        "/api/v1/wishlist",
        headers=customer_headers,
    ).json()] == [1]
    assert client.get("/api/v1/wishlist", headers=other_headers).json() == []
    assert client.put("/api/v1/wishlist/items/999", headers=customer_headers).status_code == 404
    admin_headers = {
        "Authorization": f"Bearer {client.app.state.admin_access_token}",
    }
    assert client.get("/api/v1/wishlist", headers=admin_headers).status_code == 403

    removed = client.delete("/api/v1/wishlist/items/1", headers=customer_headers)
    assert removed.status_code == 204
    assert client.get("/api/v1/wishlist", headers=customer_headers).json() == []


def test_reviews_require_delivered_owned_purchase_and_admin_moderation(
    client,
    admin_headers,
):
    customer_headers = register_customer(client)
    other_headers = register_customer(
        client,
        email="review-other@example.com",
        phone="9876543211",
    )
    order = place_order(client, customer_headers, {1: 1})
    order_item_id = order["items"][0]["id"]
    review_payload = {
        "order_item_id": order_item_id,
        "rating": 5,
        "body": "Fresh product and carefully packed.",
    }

    assert client.post("/api/v1/reviews", headers=customer_headers, json=review_payload).status_code == 409
    deliver_order(client, admin_headers, order["id"])
    assert client.post("/api/v1/reviews", headers=other_headers, json=review_payload).status_code == 404

    created = client.post("/api/v1/reviews", headers=customer_headers, json=review_payload)
    assert created.status_code == 201, created.text
    assert created.json()["status"] == "pending"
    assert created.json()["reviewer"] == "Verified customer"
    assert client.post("/api/v1/reviews", headers=customer_headers, json=review_payload).status_code == 409
    assert client.get("/api/v1/products/1/reviews").json()["review_count"] == 0

    pending = client.get("/api/v1/admin/reviews?review_status=pending", headers=admin_headers)
    assert pending.status_code == 200
    assert len(pending.json()) == 1
    moderated = client.patch(
        f"/api/v1/admin/reviews/{created.json()['id']}",
        headers=admin_headers,
        json={"status": "approved"},
    )
    assert moderated.status_code == 200
    assert moderated.json()["status"] == "approved"
    public = client.get("/api/v1/products/1/reviews")
    assert public.status_code == 200
    assert public.json()["average_rating"] == 5
    assert public.json()["review_count"] == 1
    assert "review-other@example.com" not in public.text


def test_reorder_uses_live_prices_stock_and_owner_access(client, db_session):
    customer_headers = register_customer(client)
    other_headers = register_customer(
        client,
        email="reorder-other@example.com",
        phone="9876543211",
    )
    order = place_order(client, customer_headers, {1: 2})
    product = db_session.get(Product, 1)
    inventory = db_session.query(Inventory).filter_by(product_id=1).one()
    product.price_paise = 31500
    inventory.on_hand = 1
    db_session.commit()

    assert client.post(
        f"/api/v1/orders/{order['id']}/reorder",
        headers=other_headers,
    ).status_code == 404
    response = client.post(
        f"/api/v1/orders/{order['id']}/reorder",
        headers=customer_headers,
    )
    assert response.status_code == 200, response.text
    assert response.json()["cart"]["subtotal_paise"] == 31500
    assert response.json()["cart"]["items"][0]["unit_price_paise"] == 31500
    assert response.json()["cart"]["items"][0]["quantity"] == 1
    assert response.json()["unavailable_products"] == ["Chicken Curry Cut"]


def test_recommendations_only_use_related_catalog_and_delivered_purchase_data(client, db_session, admin_headers):
    product_two = Product(
        name="Chicken Breast",
        slug="chicken-breast",
        category_id=1,
        description="Fresh breast",
        image_url="",
        subcategory="Boneless",
        variation_group="chicken-breast",
        price_paise=34900,
        unit_label="500 g",
        is_active=True,
    )
    db_session.add(product_two)
    db_session.flush()
    db_session.add(Inventory(product_id=product_two.id, on_hand=5))
    db_session.commit()
    product_two_id = product_two.id

    empty = client.get("/api/v1/products/1/recommendations")
    assert empty.status_code == 200
    assert empty.json()["frequently_bought_together"] == []
    assert empty.json()["popular_products"] == []

    customer_headers = register_customer(client)
    order = place_order(client, customer_headers, {1: 1, product_two_id: 1})
    deliver_order(client, admin_headers, order["id"])
    response = client.get("/api/v1/products/1/recommendations")
    assert response.status_code == 200
    assert product_two_id in [
        item["id"] for item in response.json()["frequently_bought_together"]
    ]
    assert product_two_id in [item["id"] for item in response.json()["related_products"]]
    assert {1, product_two_id}.issubset({
        item["id"] for item in response.json()["popular_products"]
    })


def test_notifications_are_private_order_updates_and_promotions_require_opt_in(
    client,
    admin_headers,
):
    customer_headers = register_customer(client)
    other_headers = register_customer(
        client,
        email="notifications-other@example.com",
        phone="9876543211",
    )
    default_preferences = client.get(
        "/api/v1/notifications/preferences",
        headers=customer_headers,
    )
    assert default_preferences.json() == {"promotional_offers_enabled": False}
    assert client.put(
        "/api/v1/notifications/preferences",
        headers=customer_headers,
        json={"promotional_offers_enabled": True},
    ).json() == {"promotional_offers_enabled": True}

    coupon = client.post(
        "/api/v1/admin/coupons",
        headers=admin_headers,
        json={
            "code": "OPTIN10",
            "description": "A verified offer",
            "discount_type": "percentage",
            "discount_value": 10,
            "minimum_order_paise": 0,
            "is_active": True,
        },
    )
    assert coupon.status_code == 201
    promo_notifications = client.get(
        "/api/v1/notifications",
        headers=customer_headers,
    ).json()
    assert [item["event_type"] for item in promo_notifications] == ["promotion"]
    assert client.get("/api/v1/notifications", headers=other_headers).json() == []

    order = place_order(client, customer_headers, {1: 1})
    notifications = client.get(
        "/api/v1/notifications",
        headers=customer_headers,
    ).json()
    confirmation = next(item for item in notifications if item["event_type"] == "order_confirmation")
    assert order["order_number"] in confirmation["body"]
    assert client.patch(
        f"/api/v1/notifications/{confirmation['id']}/read",
        headers=other_headers,
    ).status_code == 404
    read = client.patch(
        f"/api/v1/notifications/{confirmation['id']}/read",
        headers=customer_headers,
    )
    assert read.status_code == 200
    assert datetime.fromisoformat(read.json()["read_at"])
