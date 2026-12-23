from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import Category, Product, Subcategory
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
            assert next(item for item in categories if item.slug == "mutton").image_url == "/placeholders/mutton.svg"
            assert len(subcategories) == 12
            assert all(
                item.image_url.startswith(("/product-images/", "/placeholders/"))
                for item in subcategories
            )
            assert all(
                item.image_url == "/placeholders/mutton.svg"
                for item in subcategories
                if item.category.slug == "mutton"
            )
            subcategories_by_name = {
                (item.category.slug, item.name): item.image_url
                for item in subcategories
            }
            assert subcategories_by_name[("chicken", "Special Chicken Cuts")] == "/placeholders/chicken.svg"
            assert subcategories_by_name[("seafood", "Fish")] == "/placeholders/seafood.svg"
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
            assert products_by_slug["chicken-curry-cut"].image_url == "/product-images/chicken-pieces.jpg"
            assert products_by_slug["boneless-chicken-breast"].image_url == "/product-images/chicken-breast.jpg"
            assert products_by_slug["chicken-lollipop"].image_url == ""
            assert products_by_slug["boneless-mutton-cubes"].image_url == ""
            assert sum(item.is_active and bool(item.image_url) for item in products) >= 12
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
