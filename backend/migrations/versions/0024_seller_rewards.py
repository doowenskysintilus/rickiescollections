"""quarterly gifts for the best sellers

Revision ID: 0024
Revises: 0023
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0024"
down_revision: str | None = "0023"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "seller_rewards",
        sa.Column("id", ID, primary_key=True, autoincrement=True),
        sa.Column(
            "seller_id",
            ID,
            sa.ForeignKey(
                "sellers.id", ondelete="CASCADE", name="fk_seller_rewards_seller_id_sellers"
            ),
            nullable=False,
        ),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("basis", sa.String(10), nullable=False),
        sa.Column("place", sa.Integer(), nullable=False),
        sa.Column("orders", sa.Integer(), nullable=False),
        sa.Column("revenue", sa.Numeric(12, 2), nullable=False),
        sa.Column(
            "product_id",
            ID,
            sa.ForeignKey(
                "products.id", ondelete="SET NULL", name="fk_seller_rewards_product_id_products"
            ),
            nullable=True,
        ),
        sa.Column("gift", sa.String(200), nullable=False),
        sa.Column("gift_en", sa.String(200), nullable=False),
        sa.Column("delivered_at", sa.DateTime(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint("seller_id", "period_start", name="uq_seller_rewards_seller_id"),
    )
    op.create_index("ix_seller_rewards_product_id", "seller_rewards", ["product_id"])


def downgrade() -> None:
    op.drop_table("seller_rewards")
