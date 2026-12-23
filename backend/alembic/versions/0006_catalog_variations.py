"""Add SKU grouping and subcategories to the catalog.

Revision ID: 0006_catalog_variations
Revises: 0005_email_password_customer_auth
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0006_catalog_variations"
down_revision: Union[str, Sequence[str], None] = "0005_email_password_customer_auth"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "products",
        sa.Column("subcategory", sa.String(length=100), nullable=False, server_default=""),
    )
    op.add_column(
        "products",
        sa.Column("variation_group", sa.String(length=160), nullable=False, server_default=""),
    )
    op.create_index("ix_products_subcategory", "products", ["subcategory"])
    op.create_index("ix_products_variation_group", "products", ["variation_group"])


def downgrade() -> None:
    op.drop_index("ix_products_variation_group", table_name="products")
    op.drop_index("ix_products_subcategory", table_name="products")
    op.drop_column("products", "variation_group")
    op.drop_column("products", "subcategory")
