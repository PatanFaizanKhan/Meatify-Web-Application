import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import User
from app.security import verify_password
import app.admin_setup as admin_setup


def test_admin_setup_creates_and_explicitly_resets_password_without_duplicate_accounts(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)
    monkeypatch.setattr(admin_setup, "SessionLocal", testing_session)
    monkeypatch.setenv("MEATIFY_INITIAL_ADMIN_EMAIL", "Meatify@example.com")
    monkeypatch.setenv("MEATIFY_INITIAL_ADMIN_PASSWORD", "FirstSecureAdminPass10!")

    try:
        assert admin_setup.initialize_admin_account() == "created"
        with testing_session() as db:
            user = db.query(User).filter_by(email="meatify@example.com").one()
            initial_hash = user.password_hash
            initial_version = user.token_version
            assert user.role == "admin"
            assert user.must_change_password is True
            assert verify_password("FirstSecureAdminPass10!", user.password_hash)

        monkeypatch.setenv("MEATIFY_INITIAL_ADMIN_PASSWORD", "SecondSecureAdminPass11!")
        assert admin_setup.initialize_admin_account() == "unchanged"
        with testing_session() as db:
            user = db.query(User).filter_by(email="meatify@example.com").one()
            assert user.password_hash == initial_hash
            assert user.token_version == initial_version

        assert admin_setup.initialize_admin_account(reset_existing_password=True) == "reset"
        with testing_session() as db:
            user = db.query(User).filter_by(email="meatify@example.com").one()
            assert user.password_hash != initial_hash
            assert user.must_change_password is True
            assert user.token_version == initial_version + 1
            assert verify_password("SecondSecureAdminPass11!", user.password_hash)
            assert db.query(User).filter_by(email="meatify@example.com").count() == 1
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_admin_setup_refuses_to_promote_an_existing_customer(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)
    monkeypatch.setattr(admin_setup, "SessionLocal", testing_session)
    monkeypatch.setenv("MEATIFY_INITIAL_ADMIN_EMAIL", "existing@example.com")
    monkeypatch.setenv("MEATIFY_INITIAL_ADMIN_PASSWORD", "SecureAdminPass12!")
    with testing_session() as db:
        db.add(
            User(
                email="existing@example.com",
                password_hash="existing",
                full_name="Existing Customer",
                role="customer",
            )
        )
        db.commit()

    try:
        with pytest.raises(RuntimeError, match="different-role account"):
            admin_setup.initialize_admin_account(reset_existing_password=True)
        with testing_session() as db:
            assert db.query(User).filter_by(email="existing@example.com").one().role == "customer"
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
