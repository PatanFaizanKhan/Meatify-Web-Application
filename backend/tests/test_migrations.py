from alembic import command
from alembic.config import Config
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Order, User


ALEMBIC_CONFIG = Path(__file__).resolve().parents[1] / "alembic.ini"


def migration_config(database_path) -> Config:
    config = Config(ALEMBIC_CONFIG)
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database_path.as_posix()}")
    return config


def test_fresh_migration_and_rollback(tmp_path):
    database_path = tmp_path / "fresh.db"
    config = migration_config(database_path)

    command.upgrade(config, "0006_catalog_variations")
    database_url = f"sqlite:///{database_path.as_posix()}"
    setup_engine = create_engine(database_url)
    with setup_engine.begin() as connection:
        connection.execute(text(
            "INSERT INTO categories (id, name, slug, description, sort_order, is_active) "
            "VALUES (1, 'Chicken', 'chicken', 'Fresh chicken', 1, 1)"
        ))
        connection.execute(text(
            "INSERT INTO products "
            "(id, category_id, name, slug, description, image_url, subcategory, variation_group, "
            "price_paise, unit_label, is_active, sort_order) "
            "VALUES (1, 1, 'Curry Cut', 'curry-cut', 'Fresh cut', '', 'Curry Cuts', 'curry-cut', "
            "28900, '500 g', 1, 1)"
        ))
        connection.execute(text(
            "INSERT INTO inventory (id, product_id, on_hand, reserved, low_stock_threshold) "
            "VALUES (1, 1, 10, 0, 5)"
        ))
    setup_engine.dispose()

    command.upgrade(config, "head")
    database_url = f"sqlite:///{database_path.as_posix()}"
    inspection_engine = create_engine(database_url)
    inspector = inspect(inspection_engine)
    tables = set(inspector.get_table_names())
    assert {
        "categories",
        "products",
        "serviceable_pincodes",
        "users",
        "addresses",
        "inventory",
        "cart_items",
        "orders",
        "order_items",
        "order_status_history",
        "payments",
        "payment_transactions",
        "deliveries",
        "inventory_transactions",
        "product_images",
        "coupons",
        "coupon_redemptions",
        "password_reset_tokens",
        "wishlist_items",
        "product_reviews",
        "notification_preferences",
        "customer_notifications",
    }.issubset(tables)
    assert "otp_rate_limits" not in tables
    assert "phone_verified_at" not in {
        column["name"] for column in inspector.get_columns("users")
    }
    assert "city" in {column["name"] for column in inspector.get_columns("serviceable_pincodes")}
    product_columns = {column["name"] for column in inspector.get_columns("products")}
    assert {"subcategory", "variation_group"}.issubset(product_columns)
    assert "subcategory_id" in product_columns
    assert "must_change_password" in {
        column["name"] for column in inspector.get_columns("users")
    }
    assert "token_version" in {
        column["name"] for column in inspector.get_columns("users")
    }
    assert {"idempotency_key"}.issubset({
        column["name"] for column in inspector.get_columns("orders")
    })
    with inspection_engine.connect() as connection:
        assert connection.scalar(text("SELECT product_id FROM inventory WHERE id = 1")) == 1
        assert connection.scalar(text("SELECT subcategory_id FROM products WHERE id = 1")) is not None
        assert connection.execute(text("PRAGMA foreign_key_check")).all() == []
    command.check(config)
    with pytest.raises(IntegrityError):
        with inspection_engine.begin() as connection:
            connection.execute(text(
                "INSERT INTO serviceable_pincodes "
                "(pincode, area, is_serviceable, delivery_fee_paise, minimum_order_paise) "
                "VALUES ('560038', 'Indiranagar', 1, -1, 0)"
            ))
    inspection_engine.dispose()

    command.downgrade(config, "0001_catalog_baseline")
    inspection_engine = create_engine(database_url)
    tables_after_rollback = set(inspect(inspection_engine).get_table_names())
    assert {"categories", "products", "serviceable_pincodes"}.issubset(tables_after_rollback)
    assert "orders" not in tables_after_rollback
    inspection_engine.dispose()


def test_email_auth_migration_removes_otp_schema_without_losing_users(tmp_path):
    database_path = tmp_path / "email_auth.db"
    config = migration_config(database_path)
    database_url = f"sqlite:///{database_path.as_posix()}"
    command.upgrade(config, "0004_phone_otp_auth")

    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text(
            "INSERT INTO users "
            "(email, password_hash, full_name, phone, role, is_active, phone_verified_at, created_at) "
            "VALUES ('customer@example.com', 'hashed', 'Customer', NULL, 'customer', 1, NULL, "
            "'2026-01-01 00:00:00')"
        ))

    command.upgrade(config, "head")
    inspector = inspect(engine)
    assert "otp_rate_limits" not in inspector.get_table_names()
    assert "phone_verified_at" not in {
        column["name"] for column in inspector.get_columns("users")
    }
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT email FROM users")) == "customer@example.com"
        assert connection.scalar(
            text("SELECT must_change_password FROM users WHERE email = 'customer@example.com'")
        ) in (False, 0)

    command.downgrade(config, "0004_phone_otp_auth")
    inspector = inspect(engine)
    assert "otp_rate_limits" in inspector.get_table_names()
    assert "phone_verified_at" in {
        column["name"] for column in inspector.get_columns("users")
    }
    engine.dispose()


def test_catalog_data_survives_upgrade_and_rollback(tmp_path):
    database_path = tmp_path / "legacy_catalog.db"
    config = migration_config(database_path)
    database_url = f"sqlite:///{database_path.as_posix()}"
    command.upgrade(config, "0001_catalog_baseline")

    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(text(
            "INSERT INTO categories (id, name, slug, description, sort_order, is_active) "
            "VALUES (1, 'Chicken', 'chicken', 'Fresh chicken', 1, 1)"
        ))
        connection.execute(text(
            "INSERT INTO products "
            "(id, category_id, name, slug, description, image_url, price_paise, unit_label, is_active, sort_order) "
            "VALUES (1, 1, 'Curry Cut', 'curry-cut', 'Fresh cut', '', 28900, '500 g', 1, 1)"
        ))
        connection.execute(text(
            "INSERT INTO serviceable_pincodes "
            "(id, pincode, area, is_serviceable, delivery_fee_paise, minimum_order_paise) "
            "VALUES (1, '560038', 'Indiranagar', 1, 2500, 49900)"
        ))

    command.upgrade(config, "head")
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT name FROM categories WHERE id = 1")) == "Chicken"
        assert connection.scalar(text("SELECT price_paise FROM products WHERE id = 1")) == 28900
        assert connection.scalar(text("SELECT area FROM serviceable_pincodes WHERE id = 1")) == "Indiranagar"
        assert connection.scalar(text("SELECT city FROM serviceable_pincodes WHERE id = 1")) == "Bengaluru"

    command.downgrade(config, "0001_catalog_baseline")
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT name FROM categories WHERE id = 1")) == "Chicken"
        assert connection.scalar(text("SELECT area FROM serviceable_pincodes WHERE id = 1")) == "Indiranagar"
    engine.dispose()


def test_existing_commerce_schema_can_be_upgraded_without_losing_orders(tmp_path):
    database_path = tmp_path / "existing_commerce.db"
    config = migration_config(database_path)
    database_url = f"sqlite:///{database_path.as_posix()}"
    engine = create_engine(database_url)
    command.upgrade(config, "0002_existing_commerce_schema")
    with engine.begin() as connection:
        connection.execute(text(
            "INSERT INTO users "
            "(id, email, password_hash, full_name, phone, role, is_active, created_at) "
            "VALUES (1, 'customer@example.com', 'hashed', 'Customer', NULL, 'customer', 1, '2026-01-01 00:00:00')"
        ))
        connection.execute(text(
            "INSERT INTO addresses "
            "(id, user_id, label, recipient_name, phone, line1, line2, landmark, pincode) "
            "VALUES (1, 1, 'Home', 'Customer', '+919876543210', '12 Example Road', '', '', '560038')"
        ))
        connection.execute(text(
            "INSERT INTO serviceable_pincodes "
            "(id, pincode, area, is_serviceable, delivery_fee_paise, minimum_order_paise) "
            "VALUES (1, '560038', 'Indiranagar', 1, 2500, 0)"
        ))
        connection.execute(text(
            "INSERT INTO orders "
            "(id, order_number, user_id, address_id, pincode, status, payment_method, payment_status, "
            "subtotal_paise, delivery_fee_paise, total_paise, delivery_slot, notes, created_at, updated_at) "
            "VALUES (1, 'MF-EXISTING-1', 1, 1, '560038', 'confirmed', 'cod', 'pending', "
            "28900, 2500, 31400, 'Next available', '', '2026-01-01 00:00:00', '2026-01-01 00:00:00')"
        ))
        connection.execute(text("DROP TABLE alembic_version"))

    command.stamp(config, "0002_existing_commerce_schema")
    command.upgrade(config, "head")
    with Session(engine) as db:
        saved = db.get(Order, 1)
        assert saved is not None
        assert saved.order_number == "MF-EXISTING-1"
        assert db.get(User, saved.user_id).email == "customer@example.com"
        assert saved.delivery_recipient_name == "Customer"
        assert saved.delivery_line1 == "12 Example Road"
        assert saved.delivery_area_snapshot == "Indiranagar"
        assert saved.delivery_fee_paise == 2500
    engine.dispose()
