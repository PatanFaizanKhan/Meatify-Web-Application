import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"
os.environ["JWT_SECRET"] = "test-only-signing-secret-not-for-production-123456"

from app.database import Base, get_db
from app.main import app
from app.models import Category, Inventory, Product, ServiceablePincode, User
from app.security import create_access_token


@pytest.fixture
def client():
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSession = sessionmaker(bind=test_engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=test_engine)

    with TestingSession.begin() as db:
        chicken = Category(name="Chicken", slug="chicken", description="Fresh chicken")
        hidden = Category(name="Hidden", slug="hidden", is_active=False)
        db.add_all([chicken, hidden])
        db.flush()
        product = Product(
            name="Chicken Curry Cut",
            slug="chicken-curry-cut",
            category_id=chicken.id,
            description="Fresh curry pieces",
            image_url="",
            price_paise=28900,
            unit_label="500 g",
        )
        db.add_all([
            product,
            Product(
                name="Unlisted Product",
                slug="unlisted",
                category_id=hidden.id,
                description="Not visible",
                image_url="",
                price_paise=10000,
            ),
        ])
        db.flush()
        db.add(Inventory(product_id=product.id, on_hand=10))
        db.add(ServiceablePincode(
            pincode="560038",
            area="Indiranagar",
            delivery_fee_paise=2500,
            minimum_order_paise=49900,
            free_delivery_threshold_paise=50000,
            estimated_delivery_minutes=90,
        ))
        db.add(ServiceablePincode(
            pincode="560999",
            area="Inactive Area",
            is_serviceable=False,
            delivery_fee_paise=2500,
            minimum_order_paise=0,
        ))
        admin = User(
            email="admin@example.com",
            password_hash="unused-test-password-hash",
            full_name="Test Admin",
            role="admin",
        )
        db.add(admin)
        db.flush()
        admin_id = admin.id

    def override_get_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        test_client.app.state.test_session_factory = TestingSession
        with TestingSession() as db:
            test_client.app.state.admin_access_token = create_access_token(db.get(User, admin_id))
        yield test_client
    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()


@pytest.fixture
def admin_headers(client):
    return {
        "Authorization": f"Bearer {client.app.state.admin_access_token}",
    }


@pytest.fixture
def db_session(client):
    session = client.app.state.test_session_factory()
    try:
        yield session
    finally:
        session.close()
