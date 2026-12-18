"""transport review per supplier item, carrier warning on shipments

Revision ID: 0013
Revises: 0012
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013"
down_revision: str | None = "0012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
TABLE = "shipping_reviews"


def upgrade() -> None:
    op.create_table(
        TABLE,
        sa.Column("id", ID, autoincrement=True, nullable=False),
        sa.Column("supplier_product_id", ID, nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "SHIPPING_REVIEW_REQUIRED",
                "SHIPPING_APPROVED",
                "SHIPPING_RESTRICTED",
                "DESTINATION_NOT_SUPPORTED",
                name="shipping_status",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("transport_class", sa.String(120), nullable=False),
        sa.Column("contains_alcohol", sa.Boolean(), nullable=True),
        sa.Column("safety_sheet", sa.String(500), nullable=False),
        sa.Column("air_allowed", sa.Boolean(), nullable=True),
        sa.Column("carriers", sa.JSON(), nullable=False),
        sa.Column("carrier_restrictions", sa.Text(), nullable=False),
        sa.Column("countries", sa.JSON(), nullable=False),
        sa.Column("excluded_regions", sa.JSON(), nullable=False),
        sa.Column("packaging", sa.Text(), nullable=False),
        sa.Column("documents", sa.Text(), nullable=False),
        sa.Column("customs_restrictions", sa.Text(), nullable=False),
        sa.Column("evidence", sa.String(500), nullable=False),
        sa.Column("reviewed_by_user_id", ID, nullable=True),
        sa.Column("reviewed_on", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["supplier_product_id"],
            ["supplier_products.id"],
            name=op.f(f"fk_{TABLE}_supplier_product_id_supplier_products"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by_user_id"],
            ["users.id"],
            name=op.f(f"fk_{TABLE}_reviewed_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{TABLE}")),
        sa.UniqueConstraint("supplier_product_id", name=op.f(f"uq_{TABLE}_supplier_product_id")),
    )
    op.create_index(op.f(f"ix_{TABLE}_reviewed_by_user_id"), TABLE, ["reviewed_by_user_id"])
    op.add_column("shipments", sa.Column("compliance_note", sa.String(300), nullable=True))


def downgrade() -> None:
    op.drop_column("shipments", "compliance_note")
    op.drop_table(TABLE)
