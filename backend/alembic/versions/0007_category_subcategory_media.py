"""Add category and subcategory image records.

Revision ID: 0007_category_subcategory_media
Revises: 0006_catalog_variations
"""
import re
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0007_category_subcategory_media"
down_revision: Union[str, Sequence[str], None] = "0006_catalog_variations"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _slugify(value: str) -> str:
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", value.lower())).strip("-")[:120]


def upgrade() -> None:
    op.add_column(
        "categories",
        sa.Column("image_url", sa.String(length=500), nullable=False, server_default=""),
    )
    op.add_column(
        "categories",
        sa.Column("image_alt", sa.String(length=160), nullable=False, server_default=""),
    )
    op.create_table(
        "subcategories",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("image_url", sa.String(length=500), nullable=False, server_default=""),
        sa.Column("image_alt", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.ForeignKeyConstraint(["category_id"], ["categories.id"]),
        sa.UniqueConstraint("category_id", "slug", name="uq_subcategories_category_slug"),
        sa.UniqueConstraint("category_id", "name", name="uq_subcategories_category_name"),
    )
    op.create_index("ix_subcategories_category_id", "subcategories", ["category_id"])
    op.create_index("ix_subcategories_is_active", "subcategories", ["is_active"])
    with op.batch_alter_table("products") as batch:
        batch.add_column(sa.Column("subcategory_id", sa.Integer(), nullable=True))
        batch.create_foreign_key(
            "fk_products_subcategory_id_subcategories",
            "subcategories",
            ["subcategory_id"],
            ["id"],
        )
    op.create_index("ix_products_subcategory_id", "products", ["subcategory_id"])

    connection = op.get_bind()
    subcategory_table = sa.table(
        "subcategories",
        sa.column("id", sa.Integer),
        sa.column("category_id", sa.Integer),
        sa.column("name", sa.String),
        sa.column("slug", sa.String),
        sa.column("sort_order", sa.Integer),
        sa.column("is_active", sa.Boolean),
    )
    product_table = sa.table(
        "products",
        sa.column("id", sa.Integer),
        sa.column("category_id", sa.Integer),
        sa.column("subcategory", sa.String),
        sa.column("subcategory_id", sa.Integer),
    )
    rows = connection.execute(
        sa.select(product_table.c.category_id, product_table.c.subcategory)
        .where(product_table.c.subcategory != "")
        .distinct()
        .order_by(product_table.c.category_id, product_table.c.subcategory)
    ).all()
    for sort_order, (category_id, name) in enumerate(rows):
        slug = _slugify(name)
        inserted_id = connection.execute(
            sa.insert(subcategory_table)
            .values(
                category_id=category_id,
                name=name,
                slug=slug,
                sort_order=sort_order,
                is_active=True,
            )
            .returning(subcategory_table.c.id)
        ).scalar_one()
        connection.execute(
            sa.update(product_table)
            .where(
                product_table.c.category_id == category_id,
                product_table.c.subcategory == name,
            )
            .values(subcategory_id=inserted_id)
        )


def downgrade() -> None:
    op.drop_index("ix_products_subcategory_id", table_name="products")
    with op.batch_alter_table("products") as batch:
        batch.drop_constraint("fk_products_subcategory_id_subcategories", type_="foreignkey")
        batch.drop_column("subcategory_id")
    op.drop_index("ix_subcategories_is_active", table_name="subcategories")
    op.drop_index("ix_subcategories_category_id", table_name="subcategories")
    op.drop_table("subcategories")
    op.drop_column("categories", "image_alt")
    op.drop_column("categories", "image_url")
