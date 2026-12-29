"""Add verified product compare-at pricing."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0011_product_compare_at_price"
down_revision: Union[str, Sequence[str], None] = "0010_password_recovery"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("products") as batch_op:
        batch_op.add_column(sa.Column("compare_at_price_paise", sa.Integer(), nullable=True))
        batch_op.create_check_constraint(
            "ck_products_compare_at_price",
            "compare_at_price_paise IS NULL OR "
            "(price_paise > 0 AND compare_at_price_paise > price_paise)",
        )


def downgrade() -> None:
    with op.batch_alter_table("products") as batch_op:
        batch_op.drop_constraint("ck_products_compare_at_price", type_="check")
        batch_op.drop_column("compare_at_price_paise")
