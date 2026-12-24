"""Require temporary staff passwords to be changed.

Revision ID: 0008_staff_password_change
Revises: 0007_category_subcategory_media
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0008_staff_password_change"
down_revision: Union[str, Sequence[str], None] = "0007_category_subcategory_media"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "must_change_password",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "must_change_password")
