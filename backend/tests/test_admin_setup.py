import io
import re

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base
from app.models import User
from app.security import verify_password
import app.admin_setup as admin_setup


def test_generated_admin_password_is_printed_once_and_requires_first_login_change(monkeypatch):
    class InteractiveOutput(io.StringIO):
        def isatty(self):
            return True

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)
    monkeypatch.setattr(admin_setup, "SessionLocal", testing_session)
    output = InteractiveOutput()
    monkeypatch.setattr(admin_setup.sys, "stdout", output)
    monkeypatch.setattr(admin_setup.sys, "argv", ["admin_setup", "--generate-password"])
    monkeypatch.setenv("MEATIFY_INITIAL_ADMIN_EMAIL", "admin@meatify.in")
    monkeypatch.setenv("MEATIFY_INITIAL_ADMIN_PHONE", "9988776611")
    monkeypatch.setenv("MEATIFY_INITIAL_ADMIN_NAME", "Meatify Administrator")
    monkeypatch.delenv("MEATIFY_INITIAL_ADMIN_PASSWORD", raising=False)

    try:
        admin_setup.main()
        match = re.search(r"Temporary password: (\S+)", output.getvalue())
        assert match is not None
        assert "Phone number: 9988776611" in output.getvalue()
        password = match.group(1)
        assert len(password) >= 12
        assert re.search(r"[A-Z]", password)
        assert re.search(r"[a-z]", password)
        assert re.search(r"[0-9]", password)
        assert re.search(r"[^A-Za-z0-9]", password)
        assert "Account action: created" in output.getvalue()

        with testing_session() as db:
            user = db.query(User).filter_by(email="admin@meatify.in").one()
            assert user.full_name == "Meatify Administrator"
            assert user.role == "admin"
            assert user.phone == "9988776611"
            assert user.is_active is True
            assert user.must_change_password is True
            assert verify_password(password, user.password_hash)
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


def test_generated_admin_setup_refuses_to_print_password_without_interactive_terminal(monkeypatch):
    output = io.StringIO()
    monkeypatch.setattr(admin_setup.sys, "stdout", output)
    monkeypatch.setattr(admin_setup.sys, "argv", ["admin_setup", "--generate-password"])

    with pytest.raises(SystemExit):
        admin_setup.main()

    assert "Temporary password" not in output.getvalue()


def test_generated_admin_setup_refuses_to_create_a_second_admin(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)
    monkeypatch.setattr(admin_setup, "SessionLocal", testing_session)
    monkeypatch.setenv("MEATIFY_INITIAL_ADMIN_EMAIL", "admin@meatify.in")
    with testing_session() as db:
        db.add(
            User(
                email="existing-admin@example.com",
                password_hash="existing",
                full_name="Existing Admin",
                role="admin",
            )
        )
        db.commit()

    try:
        with pytest.raises(RuntimeError, match="different email"):
            admin_setup.initialize_admin_account(
                reset_existing_password=True,
                password_override="GeneratedSecureAdminPass10!",
            )
        with testing_session() as db:
            assert db.query(User).filter_by(role="admin").count() == 1
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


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
    monkeypatch.setenv("MEATIFY_INITIAL_ADMIN_PHONE", "9988776611")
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

        generated_password = "GeneratedSecureAdminPass14!"
        assert admin_setup.initialize_admin_account(
            reset_existing_password=True,
            password_override=generated_password,
        ) == "reset"
        with testing_session() as db:
            user = db.query(User).filter_by(email="meatify@example.com").one()
            assert user.token_version == initial_version + 2
            assert user.must_change_password is True
            assert verify_password(generated_password, user.password_hash)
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
