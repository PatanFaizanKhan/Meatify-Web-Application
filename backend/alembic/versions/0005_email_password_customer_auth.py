"""Remove customer phone OTP schema.

Revision ID: 0005_email_password_customer_auth
Revises: 0004_phone_otp_auth
Create Date: 2026-12-22
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0005_email_password_customer_auth"
down_revision: Union[str, Sequence[str], None] = "0004_phone_otp_auth"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_table("otp_rate_limits")
    op.drop_column("users", "phone_verified_at")


def downgrade() -> None:
    op.add_column(
        "users",
        sa.Column("phone_verified_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_table(
        "otp_rate_limits",
        sa.Column("scope_hash", sa.String(length=64), nullable=False),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_request_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "request_count >= 0",
            name="ck_otp_rate_limits_count_nonnegative",
        ),
        sa.PrimaryKeyConstraint("scope_hash"),
    )
