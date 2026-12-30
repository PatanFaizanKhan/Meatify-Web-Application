from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import Category, Product, ProductImage, Subcategory, User
from app.security import verify_password
import app.seed as seed_module


def test_seed_creates_unique_subcategories_and_only_maps_available_cut_photos(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)
    monkeypatch.setattr(seed_module, "SessionLocal", testing_session)

    try:
        seed_module.seed()

        with testing_session() as db:
            categories = db.query(Category).all()
            subcategories = db.query(Subcategory).all()
            products = db.query(Product).all()

            assert len(categories) == 4
            assert all(
                item.image_url.startswith(("/product-images/", "/placeholders/"))
                for item in categories
            )
            categories_by_slug = {item.slug: item.image_url for item in categories}
            assert categories_by_slug == {
                "chicken": "/product-images/chicken-category.jpg",
                "mutton": "/product-images/mutton-category.jpg",
                "seafood": "/product-images/fish-category.jpg",
                "eggs": "/product-images/eggs-category.jpg",
            }
            assert len(subcategories) == 17
            assert all(
                item.image_url.startswith(("/product-images/", "/placeholders/"))
                for item in subcategories
            )
            subcategories_by_name = {
                (item.category.slug, item.name): item.image_url
                for item in subcategories
            }
            assert subcategories_by_name[("chicken", "Boneless Chicken")] == "/product-images/chicken-boneless-cubes.jpg"
            assert subcategories_by_name[("chicken", "Chicken Breast Boneless")] == "/product-images/chicken-breast.jpg"
            assert subcategories_by_name[("chicken", "Chicken Drumstick")] == "/product-images/chicken-drumsticks.jpg"
            assert subcategories_by_name[("chicken", "Chicken Lollipop")] == "/product-images/chicken-lollipop.jpg"
            assert subcategories_by_name[("chicken", "Curry Cuts")] == "/product-images/chicken-curry-cut-platter.jpg"
            assert subcategories_by_name[("chicken", "Liver")] == "/product-images/chicken-livers.jpg"
            assert subcategories_by_name[("mutton", "Boneless Mutton")] == "/product-images/mutton-boneless.jpg"
            assert subcategories_by_name[("mutton", "Mutton Curry Cuts")] == "/product-images/mutton-curry-cut.jpg"
            assert subcategories_by_name[("mutton", "Mutton Kheema")] == "/product-images/mutton-keema-fresh.jpg"
            assert subcategories_by_name[("mutton", "Special Mutton Cuts")] == "/product-images/mutton-special-cuts.jpg"
            assert subcategories_by_name[("chicken", "Special Chicken Cuts")] == "/product-images/chicken-drumsticks.jpg"
            assert subcategories_by_name[("seafood", "Fish")] == "/product-images/pomfret.png"
            assert subcategories_by_name[("seafood", "Prawns")] == "/product-images/prawns.jpg"
            assert subcategories_by_name[("seafood", "Other Seafood")] == "/product-images/crab.jpg"
            assert subcategories_by_name[("eggs", "Farm Fresh Classic Eggs")] == "/product-images/classic-eggs-bowl.jpg"
            assert len({
                item.image_url for item in subcategories
                if item.category.slug == "chicken"
            }) == 6
            for category_slug in ("mutton", "seafood", "eggs"):
                image_urls = {
                    subcategory.image_url
                    for subcategory in subcategories
                    if subcategory.category.slug == category_slug
                }
                assert len(image_urls) == (4 if category_slug == "mutton" else 3)
            assert all(
                item.image_url or item.subcategory_image_url or item.category.image_url
                for item in products
            )
            assert all(
                item.subcategory_entry is not None
                for item in products
                if item.is_active
            )
            products_by_slug = {item.slug: item for item in products}
            assert len(products_by_slug) == len(products)
            assert products_by_slug["chicken-curry-cut"].image_url == "/product-images/chicken-curry-cut-platter.jpg"
            assert products_by_slug["boneless-chicken-breast"].image_url == "/product-images/chicken-breast.jpg"
            assert products_by_slug["chicken-lollipop"].image_url == "/product-images/chicken-lollipop.jpg"
            assert products_by_slug["chicken-keema"].image_url == "/product-images/chicken-keema.jpg"
            assert products_by_slug["chicken-liver"].image_url == "/product-images/chicken-livers.jpg"
            liver_variants = {
                product.unit_label: product
                for product in products
                if product.variation_group == "chicken-liver"
            }
            assert {unit: product.price_paise for unit, product in liver_variants.items()} == {
                "250 g": 11900,
                "500 g": 22900,
                "1 kg": 43900,
                "2 kg": 84900,
            }
            assert all(product.is_active and product.available_quantity == 25 for product in liver_variants.values())
            assert products_by_slug["premium-mutton-curry-cut"].image_url == "/product-images/mutton-curry-cut.jpg"
            assert products_by_slug["boneless-mutton-cubes"].image_url == "/product-images/mutton-boneless.jpg"
            assert products_by_slug["mutton-keema"].image_url == "/product-images/mutton-keema-fresh.jpg"
            assert products_by_slug["farm-fresh-white-eggs"].image_url == "/product-images/classic-eggs-bowl.jpg"
            assert products_by_slug["farm-fresh-white-eggs"].name == "Regular Eggs"
            assert products_by_slug["farm-fresh-white-eggs"].unit_label == "Pack of 6"
            assert products_by_slug["farm-fresh-white-eggs"].variation_group == "farm-fresh-classic-eggs"
            assert "farm-fresh-classic-eggs-pack-of-6" not in products_by_slug
            assert "country-eggs-pack-pack-of-6" not in products_by_slug
            assert "brown-eggs-pack-of-12" not in products_by_slug
            assert products_by_slug["mutton-curry-medium-pieces-500-g"].image_url == "/product-images/mutton-biryani-cuts.jpg"
            for draft_slug in (
                "chicken-wings-250-g",
                "chicken-thigh-boneless-250-g",
                "chicken-boneless-mini-bites-250-g",
                "mutton-liver-250-g",
                "basa-whole-250-g",
                "basa-fillets-250-g",
                "fish-fillets-250-g",
            ):
                assert draft_slug in products_by_slug
                assert not products_by_slug[draft_slug].is_active
                assert products_by_slug[draft_slug].price_paise == 0
            assert all(
                item.image_url == "/product-images/mutton-liver-fresh.jpg"
                for item in products
                if item.variation_group == "mutton-liver"
            )
            assert sum(item.is_active and bool(item.image_url) for item in products) >= 12

        with testing_session.begin() as db:
            mutton = db.query(Category).filter_by(slug="mutton").one()
            mutton.image_url = "/product-images/mutton-curry-cuts.jpg"
            db.query(Product).filter_by(slug="premium-mutton-curry-cut").one().image_url = (
                "/product-images/mutton-curry-cuts.jpg"
            )
            chicken_category = db.query(Category).filter_by(slug="chicken").one()
            chicken_category.image_url = "/product-images/chicken-breast.jpg"
            seafood_category = db.query(Category).filter_by(slug="seafood").one()
            seafood_category.image_url = "/product-images/pomfret.png"
            for subcategory in db.query(Subcategory).filter(
                Subcategory.category_id == mutton.id
            ):
                if subcategory.name == "Mutton Curry Cuts":
                    subcategory.image_url = "/product-images/mutton-curry-cuts.jpg"
                elif subcategory.name == "Boneless Mutton":
                    subcategory.image_alt = "Fresh raw boneless lamb slices"
                elif subcategory.name != "Mutton Kheema":
                    subcategory.image_url = "/product-images/goat-curry.jpg"
            custom_product = db.query(Product).filter_by(slug="boneless-chicken-breast").one()
            custom_product.image_url = "https://custom.example/custom-breast.jpg"
            db.add(ProductImage(
                product_id=custom_product.id,
                image_url="https://custom.example/custom-gallery.jpg",
                alt_text="Administrator supplied photo",
            ))
            eggs = db.query(Category).filter_by(slug="eggs").one()
            eggs.image_url = "/product-images/classic-eggs.jpg"
            classic_eggs = db.query(Subcategory).filter_by(
                category_id=eggs.id,
                name="Farm Fresh Classic Eggs",
            ).one()
            classic_eggs.image_url = "/product-images/classic-eggs.jpg"

        with testing_session() as db:
            product_ids_before_reseed = {
                product.slug: product.id
                for product in db.query(Product).all()
            }

        seed_module.seed()

        with testing_session() as db:
            assert {
                product.slug: product.id
                for product in db.query(Product).all()
            } == product_ids_before_reseed
            mutton = db.query(Category).filter_by(slug="mutton").one()
            assert mutton.image_url == "/product-images/mutton-category.jpg"
            assert db.query(Category).filter_by(slug="chicken").one().image_url == (
                "/product-images/chicken-category.jpg"
            )
            assert db.query(Category).filter_by(slug="seafood").one().image_url == (
                "/product-images/fish-category.jpg"
            )
            assert db.query(Product).filter_by(slug="premium-mutton-curry-cut").one().image_url == (
                "/product-images/mutton-curry-cut.jpg"
            )
            subcategories_by_name = {
                subcategory.name: subcategory.image_url
                for subcategory in db.query(Subcategory).filter(
                    Subcategory.category_id == mutton.id
                )
            }
            boneless_subcategory = db.query(Subcategory).filter_by(
                category_id=mutton.id,
                name="Boneless Mutton",
            ).one()
            assert boneless_subcategory.image_alt == "Fresh raw boneless mutton cubes"
            assert subcategories_by_name == {
                "Boneless Mutton": "/product-images/mutton-boneless.jpg",
                "Mutton Curry Cuts": "/product-images/mutton-curry-cut.jpg",
                "Mutton Kheema": "/product-images/mutton-keema-fresh.jpg",
                "Special Mutton Cuts": "/product-images/mutton-special-cuts.jpg",
            }
            eggs = db.query(Category).filter_by(slug="eggs").one()
            classic_eggs = db.query(Subcategory).filter_by(
                category_id=eggs.id,
                name="Farm Fresh Classic Eggs",
            ).one()
            assert eggs.image_url == "/product-images/eggs-category.jpg"
            assert classic_eggs.image_url == "/product-images/classic-eggs-bowl.jpg"
            custom_product = db.query(Product).filter_by(slug="boneless-chicken-breast").one()
            assert custom_product.image_url == "https://custom.example/custom-breast.jpg"
            assert custom_product.images[0].image_url == "https://custom.example/custom-gallery.jpg"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_seed_bootstraps_staff_accounts_idempotently_without_resetting_password(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)
    monkeypatch.setattr(seed_module, "SessionLocal", testing_session)
    monkeypatch.setenv("MEATIFY_INITIAL_ADMIN_EMAIL", " InitialAdmin@example.com ")
    monkeypatch.setenv("MEATIFY_INITIAL_ADMIN_PASSWORD", "SecureTemporaryPass9!")
    monkeypatch.setenv("MEATIFY_INITIAL_ADMIN_PHONE", "9988776611")
    monkeypatch.setenv("MEATIFY_INITIAL_DELIVERY_EMAIL", "delivery@example.com")
    monkeypatch.setenv("MEATIFY_INITIAL_DELIVERY_PASSWORD", "SecureTemporaryPass8!")
    monkeypatch.setenv("MEATIFY_INITIAL_DELIVERY_PHONE", "9988776622")

    try:
        seed_module.seed()
        with testing_session() as db:
            admin = db.query(User).filter_by(email="initialadmin@example.com").one()
            partner = db.query(User).filter_by(email="delivery@example.com").one()
            admin_hash = admin.password_hash
            admin_token_version = admin.token_version
            assert admin.role == "admin"
            assert admin.phone == "9988776611"
            assert admin.must_change_password is True
            assert admin_hash != "SecureTemporaryPass9!"
            assert verify_password("SecureTemporaryPass9!", admin_hash)
            assert partner.role == "delivery"
            assert partner.phone == "9988776622"
            assert partner.must_change_password is True

        monkeypatch.setenv("MEATIFY_INITIAL_ADMIN_PASSWORD", "AnotherTemporaryPass10!")
        monkeypatch.setenv("MEATIFY_INITIAL_ADMIN_PHONE", "9988776633")
        seed_module.seed()
        with testing_session() as db:
            admin = db.query(User).filter_by(email="initialadmin@example.com").one()
            assert admin.password_hash == admin_hash
            assert admin.phone == "9988776633"
            assert admin.token_version == admin_token_version + 1
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
