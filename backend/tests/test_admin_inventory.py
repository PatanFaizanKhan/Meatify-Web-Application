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
