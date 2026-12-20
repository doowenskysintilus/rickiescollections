"""payments made to the sellers

Revision ID: 0026
Revises: 0025
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0026"
down_revision: str | None = "0025"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "seller_payouts",
        sa.Column("id", ID, primary_key=True, autoincrement=True),
        sa.Column(
            "seller_id",
            ID,
            sa.ForeignKey(
                "sellers.id", ondelete="RESTRICT", name="fk_seller_payouts_seller_id_sellers"
            ),
            nullable=False,
        ),
        sa.Column("amount", sa.Numeric(12, 2), nullable=False),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("paid_on", sa.Date(), nullable=False),
        sa.Column("reference", sa.String(100), nullable=False),
        sa.Column(
            "recorded_by_user_id",
            ID,
            sa.ForeignKey(
                "users.id", ondelete="SET NULL", name="fk_seller_payouts_recorded_by_user_id_users"
            ),
            nullable=True,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_seller_payouts_seller_id", "seller_payouts", ["seller_id"])
    op.create_index(
        "ix_seller_payouts_recorded_by_user_id", "seller_payouts", ["recorded_by_user_id"]
    )


def downgrade() -> None:
    op.drop_table("seller_payouts")
