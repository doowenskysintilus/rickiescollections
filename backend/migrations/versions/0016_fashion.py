"""fashion: clothes, shoes, bags and accessories, their record and fashion return reasons

Revision ID: 0016
Revises: 0015
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016"
down_revision: str | None = "0015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
TABLE = "fashion_profiles"
PRODUCT_TYPES = (
    "HUMAN_HAIR",
    "SYNTHETIC_HAIR",
    "HAIRCARE",
    "ACCESSORY",
    "STYLING_TOOL",
    "JEWELRY",
    "MAKEUP",
    "FRAGRANCE",
)
FASHION_TYPES = ("APPAREL", "FOOTWEAR", "BAG", "FASHION_ACCESSORY")
RETURN_REASONS = (
    "DEFECT",
    "WRONG_ITEM",
    "DAMAGED",
    "LOST",
    "CHANGE_OF_MIND",
    "WRONG_SHADE",
    "ADVERSE_REACTION",
    "EXPIRED",
    "DEFECTIVE_PACKAGING",
)
FASHION_REASONS = ("WRONG_SIZE", "WRONG_COLOR", "NOT_AS_DESCRIBED")


def _check(table: str, name: str, column: str, values: Sequence[str]) -> None:
    """These CHECK constraints are the only place the database knows the allowed values."""

    quoted = ", ".join(f"'{value}'" for value in values)
    with op.batch_alter_table(table) as batch:
        batch.drop_constraint(op.f(f"ck_{table}_{name}"), type_="check")
        batch.create_check_constraint(op.f(f"ck_{table}_{name}"), f"{column} IN ({quoted})")


def upgrade() -> None:
    _check("products", "product_type", "product_type", (*PRODUCT_TYPES, *FASHION_TYPES))
    _check("return_requests", "return_reason", "reason", (*RETURN_REASONS, *FASHION_REASONS))
    op.create_table(
        TABLE,
        sa.Column("id", ID, autoincrement=True, nullable=False),
        sa.Column("product_id", ID, nullable=False),
        sa.Column(
            "audience",
            sa.Enum(
                "WOMEN",
                "MEN",
                "UNISEX",
                "GIRLS",
                "BOYS",
                "BABY",
                name="fashion_audience",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=True,
        ),
        sa.Column("composition", sa.JSON(), nullable=False),
        sa.Column("source", sa.String(300), nullable=True),
        sa.Column("origin_country", sa.String(2), nullable=True),
        sa.Column("care", sa.Text(), nullable=False),
        sa.Column("fit", sa.String(20), nullable=True),
        sa.Column("size_system", sa.String(10), nullable=True),
        sa.Column("seasons", sa.JSON(), nullable=False),
        sa.Column("closure", sa.String(60), nullable=True),
        sa.Column("compartments", sa.Integer(), nullable=True),
        sa.Column("strap_drop_mm", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["product_id"],
            ["products.id"],
            name=op.f(f"fk_{TABLE}_product_id_products"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{TABLE}")),
        sa.UniqueConstraint("product_id", name=op.f(f"uq_{TABLE}_product_id")),
    )


def downgrade() -> None:
    # Refused while a fashion product or a fashion return exists: delete them first.
    op.drop_table(TABLE)
    _check("return_requests", "return_reason", "reason", RETURN_REASONS)
    _check("products", "product_type", "product_type", PRODUCT_TYPES)
