def test_categories_returns_seeded_categories(client, monkeypatch):
    import app.seed as seed_module

    monkeypatch.setattr(seed_module, "SessionLocal", client.app.state.test_session_factory)
    seed_module.seed()

    response = client.get("/api/v1/categories")

    assert response.status_code == 200
    assert [category["name"] for category in response.json()] == [
        "Chicken",
        "Mutton",
        "Fish & Seafood",
        "Eggs",
    ]


def test_catalog_returns_active_products_with_category(client):
    response = client.get("/api/v1/products")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["category"]["slug"] == "chicken"


def test_catalog_filters_by_search_and_category(client):
    response = client.get("/api/v1/products", params={"q": "curry", "category": "chicken"})
    assert response.status_code == 200
    assert [item["slug"] for item in response.json()["items"]] == ["chicken-curry-cut"]

    no_match = client.get("/api/v1/products", params={"category": "mutton"})
    assert no_match.json() == {"items": [], "total": 0}


def test_unknown_category_is_empty(client):
    response = client.get("/api/v1/products", params={"category": "not-configured"})
    assert response.status_code == 200
    assert response.json()["total"] == 0


def test_catalog_exposes_grouped_sku_stock_and_filters(client, db_session):
    from app.models import Product

    product = db_session.get(Product, 1)
    product.subcategory = "Boneless Chicken"
    product.variation_group = "chicken-breast"
    db_session.commit()

    response = client.get(
        "/api/v1/products",
        params={"subcategory": "Boneless Chicken", "in_stock": "true"},
    )

    assert response.status_code == 200
    item = response.json()["items"][0]
    assert item["subcategory"] == "Boneless Chicken"
    assert item["variation_group"] == "chicken-breast"
    assert item["available_quantity"] == 10
    assert item["is_active"] is True
    assert client.get(
        "/api/v1/products",
        params={"min_price_paise": 30000},
    ).json()["total"] == 0


def test_subcategories_and_product_detail(client):
    subcategories = client.get("/api/v1/subcategories", params={"category": "chicken"})
    assert subcategories.status_code == 200

    detail = client.get("/api/v1/products/chicken-curry-cut")
    assert detail.status_code == 200
    assert detail.json()["slug"] == "chicken-curry-cut"
    assert "variations" in detail.json()
    assert "images" in detail.json()
