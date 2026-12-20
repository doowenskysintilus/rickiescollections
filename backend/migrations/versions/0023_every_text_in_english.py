"""every text of a product page in English: options, notes, care, photos, category, terms

Revision ID: 0023
Revises: 0022
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0023"
down_revision: str | None = "0022"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("products", sa.Column("texts_en", sa.JSON(), nullable=True))
    op.add_column("categories", sa.Column("name_en", sa.String(120), nullable=True))
    op.add_column("size_guides", sa.Column("notes_en", sa.Text(), nullable=True))
    op.add_column(
        "category_return_policies", sa.Column("conditions_en", sa.String(500), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("category_return_policies", "conditions_en")
    op.drop_column("size_guides", "notes_en")
    op.drop_column("categories", "name_en")
    op.drop_column("products", "texts_en")
