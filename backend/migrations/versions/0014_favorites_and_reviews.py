"""favorites and verified product reviews

Revision ID: 0014
Revises: 0013
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014"
down_revision: str | None = "0013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")


def _fk(table: str, column: str, target: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column], [f"{target}.id"], name=op.f(f"fk_{table}_{column}_{target}"), ondelete="CASCADE"
    )


def _stamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "favorites",
        sa.Column("id", ID, autoincrement=True, nullable=False),
        sa.Column("user_id", ID, nullable=False),
        sa.Column("product_id", ID, nullable=False),
        *_stamps(),
        _fk("favorites", "user_id", "users"),
        _fk("favorites", "product_id", "products"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_favorites")),
        sa.UniqueConstraint("user_id", "product_id", name=op.f("uq_favorites_user_id")),
    )
    op.create_index(op.f("ix_favorites_product_id"), "favorites", ["product_id"])

    op.create_table(
        "product_reviews",
        sa.Column("id", ID, autoincrement=True, nullable=False),
        sa.Column("product_id", ID, nullable=False),
        sa.Column("user_id", ID, nullable=False),
        sa.Column("order_id", ID, nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=False),
        sa.Column("is_visible", sa.Boolean(), nullable=False),
        *_stamps(),
        sa.CheckConstraint(
            "rating BETWEEN 1 AND 5", name=op.f("ck_product_reviews_rating_range")
        ),
        _fk("product_reviews", "product_id", "products"),
        _fk("product_reviews", "user_id", "users"),
        _fk("product_reviews", "order_id", "orders"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_product_reviews")),
        sa.UniqueConstraint(
            "product_id", "user_id", name=op.f("uq_product_reviews_product_id")
        ),
    )
    op.create_index(op.f("ix_product_reviews_user_id"), "product_reviews", ["user_id"])
    op.create_index(op.f("ix_product_reviews_order_id"), "product_reviews", ["order_id"])


def downgrade() -> None:
    op.drop_table("product_reviews")
    op.drop_table("favorites")
