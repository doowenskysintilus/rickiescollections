"""a product photo may show one colour

Revision ID: 0015
Revises: 0014
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0015"
down_revision: str | None = "0014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("product_images") as table:
        table.add_column(sa.Column("color", sa.String(length=60), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("product_images") as table:
        table.drop_column("color")
