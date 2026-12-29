import argparse
from typing import Literal

from app.database import SessionLocal
from app.seed import _bootstrap_initial_account


def initialize_admin_account(
    *,
    reset_existing_password: bool = False,
) -> Literal["created", "unchanged", "reset"]:
    with SessionLocal() as db:
        action = _bootstrap_initial_account(
            db,
            "admin",
            "MEATIFY_INITIAL_ADMIN",
            "MEATIFY Initial Administrator",
            reset_existing_password=reset_existing_password,
        )
        if action == "unconfigured":
            raise RuntimeError(
                "Set MEATIFY_INITIAL_ADMIN_EMAIL and MEATIFY_INITIAL_ADMIN_PASSWORD first"
            )
        db.commit()
        return action


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Initialize or explicitly reset the initial MEATIFY Admin account."
    )
    parser.add_argument(
        "--reset-existing-password",
        action="store_true",
        help="Replace the password of the matching active Admin and require a change at next login.",
    )
    args = parser.parse_args()
    action = initialize_admin_account(
        reset_existing_password=args.reset_existing_password,
    )
    messages = {
        "created": "Initial Admin account created; change its password at first sign-in.",
        "unchanged": "Initial Admin already exists; no account changes were made.",
        "reset": "Initial Admin password reset; change it at next sign-in.",
    }
    print(messages[action])


if __name__ == "__main__":
    main()
