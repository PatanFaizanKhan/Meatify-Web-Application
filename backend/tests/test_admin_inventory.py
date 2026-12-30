from types import SimpleNamespace

import app.media_storage as media_storage


def test_zero_inventory_adjustment_is_rejected(client, admin_headers):
    response = client.post(
        "/api/v1/admin/inventory/1/adjust",
        headers=admin_headers,
        json={"quantity_delta": 0, "reason": "count correction"},
    )
    assert response.status_code == 422


def test_admin_can_create_inactive_product_sku_and_active_sku_needs_price(client, admin_headers):
    payload = {
        "category_id": 1,
        "name": "Brown Eggs",
        "slug": "brown-eggs-pack-6",
        "description": "",
        "image_url": "",
        "subcategory": "Brown Eggs",
        "variation_group": "brown-eggs",
        "price_paise": 0,
        "unit_label": "Pack of 6",
        "is_active": False,
        "sort_order": 20,
    }

    inactive = client.post("/api/v1/admin/products", headers=admin_headers, json=payload)
    assert inactive.status_code == 201
    assert inactive.json()["available_quantity"] == 0
    assert inactive.json()["variation_group"] == "brown-eggs"

    invalid_active = client.post(
        "/api/v1/admin/products",
        headers=admin_headers,
        json={**payload, "slug": "brown-eggs-pack-12", "is_active": True},
    )
    assert invalid_active.status_code == 422


def test_admin_product_discount_requires_a_higher_compare_at_price(client, admin_headers):
    payload = {
        "category_id": 1,
        "name": "Discounted Test Chicken",
        "slug": "discounted-test-chicken",
        "description": "Test product",
        "image_url": "",
        "subcategory": "Curry Cuts",
        "variation_group": "discounted-test-chicken",
        "price_paise": 25000,
        "compare_at_price_paise": 30000,
        "unit_label": "500 g",
        "is_active": True,
        "sort_order": 21,
    }

    created = client.post("/api/v1/admin/products", headers=admin_headers, json=payload)

    assert created.status_code == 201
    assert created.json()["compare_at_price_paise"] == 30000
    assert client.get("/api/v1/products/discounted-test-chicken").json()["compare_at_price_paise"] == 30000

    invalid = client.post(
        "/api/v1/admin/products",
        headers=admin_headers,
        json={**payload, "slug": "invalid-discounted-test-chicken", "compare_at_price_paise": 25000},
    )
    assert invalid.status_code == 422


def test_admin_removes_product_from_store_without_deleting_order_history(
    client,
    admin_headers,
    db_session,
):
    from app.models import Address, Order, OrderItem, Product, User

    product = db_session.get(Product, 1)
    customer = User(
        email="archived-product-customer@example.com",
        password_hash="unused-test-password-hash",
        full_name="Archived Product Customer",
    )
    db_session.add(customer)
    db_session.flush()
    address = Address(
        user_id=customer.id,
        recipient_name=customer.full_name,
        phone="9876543210",
        line1="12 Example Road",
        pincode="560038",
    )
    db_session.add(address)
    db_session.flush()
    order = Order(
        order_number="MF-ARCHIVE-PRODUCT",
        user_id=customer.id,
        address_id=address.id,
        pincode=address.pincode,
        payment_method="cod",
        status="delivered",
        subtotal_paise=product.price_paise,
        delivery_fee_paise=0,
        total_paise=product.price_paise,
    )
    db_session.add(order)
    db_session.flush()
    order_item = OrderItem(
        order_id=order.id,
        product_id=product.id,
        product_name=product.name,
        variant_label=product.unit_label,
        quantity=1,
        unit_price_paise=product.price_paise,
        line_total_paise=product.price_paise,
    )
    db_session.add(order_item)
    db_session.commit()

    assert client.delete(f"/api/v1/admin/products/{product.id}").status_code == 401
    response = client.delete(
        f"/api/v1/admin/products/{product.id}",
        headers=admin_headers,
    )

    assert response.status_code == 204
    db_session.expire_all()
    assert db_session.get(Product, product.id).is_active is False
    assert db_session.get(OrderItem, order_item.id).product_id == product.id
    assert client.get("/api/v1/products", params={"q": product.name}).json()["total"] == 0


def test_admin_product_image_crud(client, admin_headers):
    created = client.post(
        "/api/v1/admin/products/1/images",
        headers=admin_headers,
        json={
            "image_url": "/verified/raw-chicken-500g.jpg",
            "alt_text": "Raw chicken curry pieces",
            "sort_order": 1,
            "set_primary": True,
        },
    )
    assert created.status_code == 201
    image_id = created.json()["id"]
    assert created.json()["image_url"] == "/verified/raw-chicken-500g.jpg"

    updated = client.patch(
        f"/api/v1/admin/products/1/images/{image_id}",
        headers=admin_headers,
        json={
            "image_url": "/verified/raw-chicken-curry-cut.jpg",
            "alt_text": "Raw medium chicken curry pieces",
            "sort_order": 2,
            "set_primary": True,
        },
    )
    assert updated.status_code == 200
    assert updated.json()["sort_order"] == 2

    listing = client.get("/api/v1/admin/products/1/images", headers=admin_headers)
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    deleted = client.delete(
        f"/api/v1/admin/products/1/images/{image_id}",
        headers=admin_headers,
    )
    assert deleted.status_code == 204


def test_admin_rejects_invalid_image_upload(client, admin_headers):
    response = client.post(
        "/api/v1/admin/products/1/images/upload",
        headers=admin_headers,
        data={"alt_text": "Raw chicken", "sort_order": "1", "set_primary": "true"},
        files={"file": ("not-image.txt", b"not an image", "text/plain")},
    )
    assert response.status_code == 415


def test_admin_accepts_valid_product_image_upload(client, admin_headers):
    response = client.post(
        "/api/v1/admin/products/1/images/upload",
        headers=admin_headers,
        data={"alt_text": "Raw chicken", "sort_order": "1", "set_primary": "true"},
        files={"file": ("chicken.jpg", b"\xff\xd8\xff\xdbtest-image", "image/jpeg")},
    )
    assert response.status_code == 201
    assert response.json()["image_url"].startswith("/media/products/")
    assert response.json()["alt_text"] == "Raw chicken"


def test_admin_image_upload_reports_missing_r2_configuration(client, admin_headers, monkeypatch):
    settings = SimpleNamespace(
        media_storage_backend="r2",
        r2_account_id="account123",
        r2_bucket_name="meatify-media",
        r2_access_key_id="test-access",
        r2_secret_access_key="",
        r2_public_base_url="https://media.example.com",
        media_dir="media",
        public_media_url="/media",
    )
    monkeypatch.setattr(media_storage, "get_settings", lambda: settings)

    response = client.post(
        "/api/v1/admin/products/1/images/upload",
        headers=admin_headers,
        data={"alt_text": "Raw chicken"},
        files={"file": ("chicken.jpg", b"\xff\xd8\xff\xdbtest-image", "image/jpeg")},
    )

    assert response.status_code == 503
    assert "R2_SECRET_ACCESS_KEY" in response.json()["detail"]
