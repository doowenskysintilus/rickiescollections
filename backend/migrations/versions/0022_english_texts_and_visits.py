"""English texts of products, bundles and collections; cookieless visit counts

Revision ID: 0022
Revises: 0021
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0022"
down_revision: str | None = "0021"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = ("products", "bundles", "collections")


def upgrade() -> None:
    for table in TABLES:
        op.add_column(table, sa.Column("title_en", sa.String(200), nullable=True))
        op.add_column(table, sa.Column("description_en", sa.Text(), nullable=True))
    op.create_table(
        "visits",
        sa.Column(
            "id", sa.BigInteger().with_variant(sa.Integer(), "sqlite"), primary_key=True
        ),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("visitor", sa.String(32), nullable=False),
        sa.Column("path", sa.String(200), nullable=False),
        sa.Column("referrer", sa.String(100), nullable=False),
        sa.Column("language", sa.String(2), nullable=False),
        sa.Column("views", sa.Integer(), nullable=False),
        sa.UniqueConstraint("day", "visitor", "path", name="uq_visits_day"),
    )


def downgrade() -> None:
    op.drop_table("visits")
    for table in TABLES:
        op.drop_column(table, "description_en")
        op.drop_column(table, "title_en")
