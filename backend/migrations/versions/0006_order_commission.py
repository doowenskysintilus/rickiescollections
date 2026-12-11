"""seller attribution on orders

Revision ID: 0006
Revises: 0005
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def upgrade() -> None:
    with op.batch_alter_table("orders") as batch:
        batch.add_column(sa.Column("seller_id", _ID, nullable=True))
        batch.add_column(sa.Column("commission_percent", sa.Numeric(5, 2), nullable=True))
        batch.add_column(sa.Column("commission_amount", sa.Numeric(12, 2), nullable=True))
        batch.create_foreign_key(
            op.f("fk_orders_seller_id_sellers"),
            "sellers",
            ["seller_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_index(op.f("ix_orders_seller_id"), ["seller_id"])


def downgrade() -> None:
    with op.batch_alter_table("orders") as batch:
        batch.drop_index(op.f("ix_orders_seller_id"))
        batch.drop_constraint(op.f("fk_orders_seller_id_sellers"), type_="foreignkey")
        batch.drop_column("commission_amount")
        batch.drop_column("commission_percent")
        batch.drop_column("seller_id")
