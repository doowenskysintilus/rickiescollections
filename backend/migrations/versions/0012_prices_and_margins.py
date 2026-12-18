"""category target margin, fixed price in the other currency, rates and shipping kept with orders

Revision ID: 0012
Revises: 0011
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012"
down_revision: str | None = "0011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CHECK = "ck_product_variants_other_price_positive"


def upgrade() -> None:
    op.add_column(
        "categories", sa.Column("target_margin_percent", sa.Numeric(5, 2), nullable=True)
    )
    with op.batch_alter_table("product_variants") as batch:
        batch.add_column(sa.Column("other_price", sa.Numeric(12, 2), nullable=True))
        batch.create_check_constraint(op.f(CHECK), "other_price IS NULL OR other_price > 0")
    op.add_column("orders", sa.Column("exchange_rates", sa.JSON(), nullable=True))
    op.add_column("order_items", sa.Column("unit_shipping", sa.Numeric(12, 2), nullable=True))


def downgrade() -> None:
    op.drop_column("order_items", "unit_shipping")
    op.drop_column("orders", "exchange_rates")
    with op.batch_alter_table("product_variants") as batch:
        batch.drop_constraint(op.f(CHECK), type_="check")
        batch.drop_column("other_price")
    op.drop_column("categories", "target_margin_percent")
