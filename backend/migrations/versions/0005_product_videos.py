"""product media can be videos

Revision ID: 0005
Revises: 0004
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "product_images",
        sa.Column("kind", sa.String(10), nullable=False, server_default="IMAGE"),
    )


def downgrade() -> None:
    op.drop_column("product_images", "kind")
