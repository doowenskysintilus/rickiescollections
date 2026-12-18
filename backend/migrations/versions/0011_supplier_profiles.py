"""supplier profiles with a verification status, private label packaging capabilities

Revision ID: 0011
Revises: 0010
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011"
down_revision: str | None = "0010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
TABLE = "supplier_profiles"
CAPABILITIES = (
    "CUSTOM_LOGO_PACKAGING",
    "BRANDED_GIFT_BOX",
    "CUSTOM_INSERTS",
    "THANK_YOU_CARDS",
    "CUSTOM_POUCHES",
    "PRODUCT_ENGRAVING",
    "KIT_ASSEMBLY",
    "MULTI_PRODUCT_KITTING",
    "BLIND_DROPSHIPPING",
    "CUSTOM_OUTER_PACKAGING",
)
PRIVATE_LABEL = ("CUSTOM_BOTTLE", "CUSTOM_CAP", "CUSTOM_LABEL", "PACKAGING_STORAGE")
TEXTS = {
    "website": 500,
    "country": 2,
    "warehouses": 300,
    "handling_time": 200,
    "shipping_time": 200,
    "shipping_fees": 300,
    "access_fees": 300,
    "api_docs_url": 500,
    "api_authentication": 300,
    "api_limits": 300,
    "evidence": 500,
}


def _capabilities(values: Sequence[str]) -> None:
    quoted = ", ".join(f"'{value}'" for value in values)
    name = op.f("ck_supplier_packaging_options_packaging_capability")
    with op.batch_alter_table("supplier_packaging_options") as batch:
        batch.drop_constraint(name, type_="check")
        batch.create_check_constraint(name, f"capability IN ({quoted})")


def upgrade() -> None:
    _capabilities((*CAPABILITIES, *PRIVATE_LABEL))
    op.create_table(
        TABLE,
        sa.Column("id", ID, autoincrement=True, nullable=False),
        sa.Column("supplier_id", ID, nullable=False),
        *(sa.Column(name, sa.String(size), nullable=False) for name, size in TEXTS.items()),
        *(
            sa.Column(name, sa.Text(), nullable=False)
            for name in ("brands", "dropshipping_policy", "notes")
        ),
        sa.Column("delivery_countries", sa.JSON(), nullable=False),
        sa.Column("product_types", sa.JSON(), nullable=False),
        sa.Column("read_on", sa.Date(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "NOT_VERIFIED",
                "UNDER_REVIEW",
                "VERIFIED",
                "API_AVAILABLE",
                "MANUAL_INTEGRATION",
                "INACTIVE",
                "REJECTED",
                name="supplier_status",
                native_enum=False,
                create_constraint=True,
                length=32,
            ),
            nullable=False,
        ),
        sa.Column("reviewed_by_user_id", ID, nullable=True),
        sa.Column("reviewed_on", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["supplier_id"],
            ["suppliers.id"],
            name=op.f(f"fk_{TABLE}_supplier_id_suppliers"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by_user_id"],
            ["users.id"],
            name=op.f(f"fk_{TABLE}_reviewed_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{TABLE}")),
        sa.UniqueConstraint("supplier_id", name=op.f(f"uq_{TABLE}_supplier_id")),
    )
    op.create_index(op.f(f"ix_{TABLE}_reviewed_by_user_id"), TABLE, ["reviewed_by_user_id"])


def downgrade() -> None:
    # Refused while a private label option is recorded: delete it first.
    _capabilities(CAPABILITIES)
    op.drop_table(TABLE)
