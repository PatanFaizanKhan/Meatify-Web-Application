import argparse
import os
import secrets
import string
import sys
from typing import Literal

from sqlalchemy import select

from app.database import SessionLocal
from app.models import User
from app.seed import _bootstrap_initial_account

_PASSWORD_SYMBOLS = "!@#$%^&*()-_=+"


def generate_initial_password() -> str:
    alphabet = string.ascii_letters + string.digits + _PASSWORD_SYMBOLS
    random_source = secrets.SystemRandom()
    characters = [
        random_source.choice(string.ascii_uppercase),
        random_source.choice(string.ascii_lowercase),
        random_source.choice(string.digits),
        random_source.choice(_PASSWORD_SYMBOLS),
    ]
    characters.extend(random_source.choice(alphabet) for _ in range(28))
    random_source.shuffle(characters)
    return "".join(characters)


def initialize_admin_account(
    *,
    reset_existing_password: bool = False,
    password_override: str | None = None,
) -> Literal["created", "unchanged", "phone_updated", "reset"]:
    with SessionLocal() as db:
        target_email = os.getenv("MEATIFY_INITIAL_ADMIN_EMAIL", "").strip().lower()
        if password_override is not None and target_email:
            existing_admin = db.scalar(
                select(User).where(User.role == "admin", User.email != target_email)
            )
            if existing_admin is not None:
                raise RuntimeError(
                    "An Admin already exists with a different email; set "
                    "MEATIFY_INITIAL_ADMIN_EMAIL to that account to reset it instead "
                    "of creating another Admin."
                )
        action = _bootstrap_initial_account(
            db,
            "admin",
            "MEATIFY_INITIAL_ADMIN",
            "Meatify Administrator",
            reset_existing_password=reset_existing_password,
            password_override=password_override,
        )
        if action == "unconfigured":
            required = "MEATIFY_INITIAL_ADMIN_EMAIL" if password_override is not None else (
                "MEATIFY_INITIAL_ADMIN_EMAIL and MEATIFY_INITIAL_ADMIN_PASSWORD"
            )
            raise RuntimeError(f"Set {required} first")
        db.commit()
        return action


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Initialize or explicitly reset the initial MEATIFY Admin account."
    )
    password_group = parser.add_mutually_exclusive_group()
    password_group.add_argument(
        "--reset-existing-password",
        action="store_true",
        help="Replace the password of the matching active Admin and require a change at next login.",
    )
    password_group.add_argument(
        "--generate-password",
        action="store_true",
        help="Create/reset the configured Admin using a random password shown only in an interactive terminal.",
    )
    args = parser.parse_args()
    if args.generate_password:
        if not sys.stdout.isatty():
            parser.error("--generate-password requires an interactive terminal to protect the password output")
        password = generate_initial_password()
        action = initialize_admin_account(
            reset_existing_password=True,
            password_override=password,
        )
        email = os.getenv("MEATIFY_INITIAL_ADMIN_EMAIL", "").strip().lower()
        phone = os.getenv("MEATIFY_INITIAL_ADMIN_PHONE", "").strip()
        if not phone:
            with SessionLocal() as db:
                configured_admin = db.scalar(
                    select(User).where(User.email == email, User.role == "admin")
                )
                phone = configured_admin.phone if configured_admin is not None else ""
        print("Initial Admin credentials (shown once; store them securely):")
        print(f"Phone number: {phone}")
        print(f"Temporary password: {password}")
        print(f"Account action: {action}")
        print("Change this password immediately after signing in.")
        return
    action = initialize_admin_account(
        reset_existing_password=args.reset_existing_password,
    )
    messages = {
        "created": "Initial Admin account created; change its password at first sign-in.",
        "unchanged": "Initial Admin already exists; no account changes were made.",
        "phone_updated": "Initial Admin phone number updated; existing password was preserved.",
        "reset": "Initial Admin password reset; change it at next sign-in.",
    }
    print(messages[action])


if __name__ == "__main__":
    main()
