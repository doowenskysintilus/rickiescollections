"""returns: exchange for another size or colour, return parcel, return terms by category

Revision ID: 0019
Revises: 0018
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0019"
down_revision: str | None = "0018"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
RESOLUTIONS = ("REFUND", "REPLACEMENT")


def _resolutions(values: Sequence[str]) -> None:
    """The CHECK constraint is the only place the database knows the allowed values."""

    quoted = ", ".join(f"'{value}'" for value in values)
    with op.batch_alter_table("return_requests") as batch:
        batch.drop_constraint(op.f("ck_return_requests_return_resolution"), type_="check")
        batch.create_check_constraint(
            op.f("ck_return_requests_return_resolution"), f"resolution IN ({quoted})"
        )


def upgrade() -> None:
    _resolutions((*RESOLUTIONS, "EXCHANGE"))
    with op.batch_alter_table("return_requests") as batch:
        batch.add_column(sa.Column("exchange_variant_id", ID, nullable=True))
        batch.add_column(
            sa.Column("return_carrier", sa.String(100), nullable=False, server_default="")
        )
        batch.add_column(
            sa.Column("return_tracking_number", sa.String(100), nullable=False, server_default="")
        )
        batch.add_column(
            sa.Column("return_label_url", sa.String(500), nullable=False, server_default="")
        )
        batch.add_column(sa.Column("received_at", sa.DateTime(), nullable=True))
        batch.create_foreign_key(
            op.f("fk_return_requests_exchange_variant_id_product_variants"),
            "product_variants",
            ["exchange_variant_id"],
            ["id"],
            ondelete="SET NULL",
        )
    op.create_table(
        "category_return_policies",
        sa.Column("id", ID, autoincrement=True, nullable=False),
        sa.Column("category_id", ID, nullable=False),
        sa.Column("return_days", sa.Integer(), nullable=True),
        sa.Column("exchange_allowed", sa.Boolean(), nullable=False),
        sa.Column("final_sale", sa.Boolean(), nullable=False),
        sa.Column("conditions", sa.String(500), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name=op.f("fk_category_return_policies_category_id_categories"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_category_return_policies")),
        sa.UniqueConstraint("category_id", name=op.f("uq_category_return_policies_category_id")),
    )


def downgrade() -> None:
    # Refused while an exchange is recorded: decide it otherwise first.
    op.drop_table("category_return_policies")
    with op.batch_alter_table("return_requests") as batch:
        batch.drop_constraint(
            op.f("fk_return_requests_exchange_variant_id_product_variants"), type_="foreignkey"
        )
        batch.drop_column("received_at")
        batch.drop_column("return_label_url")
        batch.drop_column("return_tracking_number")
        batch.drop_column("return_carrier")
        batch.drop_column("exchange_variant_id")
    _resolutions(RESOLUTIONS)
