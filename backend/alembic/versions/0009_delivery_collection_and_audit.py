"""Add delivery failure and COD collection fields.

Revision ID: 0009_delivery_collection
Revises: 0008_staff_password_change
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0009_delivery_collection"
down_revision: Union[str, Sequence[str], None] = "0008_staff_password_change"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("deliveries", sa.Column("failure_reason", sa.String(length=300), nullable=True))
    op.add_column(
        "deliveries",
        sa.Column("cod_collected", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.add_column(
        "deliveries",
        sa.Column("cod_collected_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "deliveries",
        sa.Column("cod_collected_by_user_id", sa.Integer(), nullable=True),
    )
    with op.batch_alter_table("deliveries") as batch:
        batch.create_index(
            "ix_deliveries_cod_collected_by_user_id",
            ["cod_collected_by_user_id"],
            unique=False,
        )
        batch.create_foreign_key(
            "fk_deliveries_cod_collector_user",
            "users",
            ["cod_collected_by_user_id"],
            ["id"],
        )


def downgrade() -> None:
    with op.batch_alter_table("deliveries") as batch:
        batch.drop_constraint("fk_deliveries_cod_collector_user", type_="foreignkey")
        batch.drop_index("ix_deliveries_cod_collected_by_user_id")
        batch.drop_column("cod_collected_by_user_id")
        batch.drop_column("cod_collected_at")
        batch.drop_column("cod_collected")
        batch.drop_column("failure_reason")
