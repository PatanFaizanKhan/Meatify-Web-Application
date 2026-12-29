from datetime import datetime, timedelta, timezone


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


def test_liver_subcategory_and_priced_products_are_available_from_catalog(client, monkeypatch):
    import app.seed as seed_module

    monkeypatch.setattr(seed_module, "SessionLocal", client.app.state.test_session_factory)
    seed_module.seed()

    subcategories = client.get("/api/v1/subcategories", params={"category": "chicken"})
    liver_subcategory = next(item for item in subcategories.json() if item["name"] == "Liver")
    assert liver_subcategory["image_url"] == "/product-images/chicken-livers.jpg"

    listing = client.get(
        "/api/v1/products",
        params={"category": "chicken", "subcategory": "Liver"},
    )
    assert listing.status_code == 200
    assert listing.json()["total"] == 4
    assert all(item["name"] == "Chicken Liver" for item in listing.json()["items"])
    assert all(item["available_quantity"] > 0 for item in listing.json()["items"])

    detail = client.get("/api/v1/products/chicken-liver")
    assert detail.status_code == 200
    assert detail.json()["image_url"] == "/product-images/chicken-livers.jpg"
    assert {item["unit_label"] for item in detail.json()["variations"]} == {
        "250 g",
        "500 g",
        "1 kg",
        "2 kg",
    }


def test_catalog_returns_active_products_with_category(client):
    response = client.get("/api/v1/products")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert body["items"][0]["category"]["slug"] == "chicken"


def test_catalog_sorts_by_price(client, db_session):
    from sqlalchemy import select
    from app.models import Category, Inventory, Product

    category = db_session.scalar(select(Category).where(Category.slug == "chicken"))
    existing = db_session.get(Product, 1)
    if category is not None:
        new_product = Product(
            category_id=existing.category_id,
            name="Premium Chicken",
            slug="premium-chicken-test",
            description="Test product",
            price_paise=49900,
            unit_label="1 kg",
            is_active=True,
            sort_order=2,
        )
        db_session.add(new_product)
        db_session.flush()
        db_session.add(Inventory(
            product_id=new_product.id,
            on_hand=10,
            reserved=0,
            low_stock_threshold=2,
        ))
        db_session.commit()

    lowest_first = client.get("/api/v1/products", params={"sort": "price-asc"})
    highest_first = client.get("/api/v1/products", params={"sort": "price-desc"})

    assert lowest_first.status_code == 200
    assert highest_first.status_code == 200
    assert [item["price_paise"] for item in lowest_first.json()["items"]] == sorted(
        item["price_paise"] for item in lowest_first.json()["items"]
    )
    assert highest_first.json()["items"][0]["price_paise"] >= lowest_first.json()["items"][0]["price_paise"]


def test_catalog_ranks_bestsellers_and_recent_popular_products_from_delivered_orders(
    client,
    db_session,
):
    from app.models import Address, Order, OrderItem, Product, User

    existing = db_session.get(Product, 1)
    customer = User(
        email="catalog-customer@example.com",
        password_hash="unused-test-password-hash",
        full_name="Catalog Customer",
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
    extra_product = Product(
        category_id=existing.category_id,
        name="Second chicken cut",
        slug="second-chicken-cut",
        description="Catalog ranking test product",
        price_paise=42000,
        unit_label="500 g",
        is_active=True,
        sort_order=2,
    )
    db_session.add_all([address, extra_product])
    db_session.flush()
    now = datetime.now(timezone.utc)
    historical_order = Order(
        order_number="MF-TEST-OLD",
        user_id=customer.id,
        address_id=address.id,
        pincode="560038",
        payment_method="cod",
        status="delivered",
        subtotal_paise=252000,
        delivery_fee_paise=0,
        total_paise=252000,
        created_at=now - timedelta(days=45),
    )
    recent_order = Order(
        order_number="MF-TEST-RECENT",
        user_id=customer.id,
        address_id=address.id,
        pincode="560038",
        payment_method="cod",
        status="delivered",
        subtotal_paise=86700,
        delivery_fee_paise=0,
        total_paise=86700,
        created_at=now - timedelta(days=2),
    )
    open_order = Order(
        order_number="MF-TEST-OPEN",
        user_id=customer.id,
        address_id=address.id,
        pincode="560038",
        payment_method="cod",
        status="confirmed",
        subtotal_paise=378000,
        delivery_fee_paise=0,
        total_paise=378000,
        created_at=now - timedelta(days=1),
    )
    db_session.add_all([historical_order, recent_order, open_order])
    db_session.flush()
    db_session.add_all([
        OrderItem(
            order_id=historical_order.id,
            product_id=extra_product.id,
            product_name=extra_product.name,
            variant_label=extra_product.unit_label,
            quantity=6,
            unit_price_paise=extra_product.price_paise,
            line_total_paise=252000,
        ),
        OrderItem(
            order_id=recent_order.id,
            product_id=existing.id,
            product_name=existing.name,
            variant_label=existing.unit_label,
            quantity=3,
            unit_price_paise=existing.price_paise,
            line_total_paise=86700,
        ),
        OrderItem(
            order_id=open_order.id,
            product_id=extra_product.id,
            product_name=extra_product.name,
            variant_label=extra_product.unit_label,
            quantity=9,
            unit_price_paise=extra_product.price_paise,
            line_total_paise=378000,
        ),
    ])
    db_session.commit()

    bestsellers = client.get("/api/v1/products", params={"sort": "bestselling"})
    popular = client.get("/api/v1/products", params={"sort": "popular"})

    assert bestsellers.status_code == popular.status_code == 200
    assert [item["slug"] for item in bestsellers.json()["items"]] == [
        "second-chicken-cut",
        "chicken-curry-cut",
    ]
    assert [item["slug"] for item in popular.json()["items"]] == ["chicken-curry-cut"]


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
