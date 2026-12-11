"""per-article sale prices and password-change session invalidation

Revision ID: 0002
Revises: 0001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

CHECK = "ck_product_variants_sale_price_valid"


def upgrade() -> None:
    op.add_column(
        "users", sa.Column("auth_version", sa.Integer(), nullable=False, server_default="0")
    )
    with op.batch_alter_table("product_variants") as batch:
        batch.add_column(sa.Column("sale_price", sa.Numeric(12, 2), nullable=True))
        batch.add_column(sa.Column("sale_starts_at", sa.DateTime(), nullable=True))
        batch.add_column(sa.Column("sale_ends_at", sa.DateTime(), nullable=True))
        batch.create_check_constraint(
            op.f(CHECK), "sale_price IS NULL OR (sale_price > 0 AND sale_price < price)"
        )


def downgrade() -> None:
    with op.batch_alter_table("product_variants") as batch:
        batch.drop_constraint(op.f(CHECK), type_="check")
        batch.drop_column("sale_ends_at")
        batch.drop_column("sale_starts_at")
        batch.drop_column("sale_price")
    op.drop_column("users", "auth_version")
