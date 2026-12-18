"""makeup: product type, cosmetic compliance, cosmetic returns, EUR supplier costs

Revision ID: 0007
Revises: 0006
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
PRODUCT_TYPES = (
    "HUMAN_HAIR",
    "SYNTHETIC_HAIR",
    "HAIRCARE",
    "ACCESSORY",
    "STYLING_TOOL",
    "JEWELRY",
)
RETURN_REASONS = ("DEFECT", "WRONG_ITEM", "DAMAGED", "LOST", "CHANGE_OF_MIND")
COSMETIC_REASONS = ("WRONG_SHADE", "ADVERSE_REACTION", "EXPIRED", "DEFECTIVE_PACKAGING")


def _enum(name: str, *values: str) -> sa.Enum:
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True, length=32)


def _check(table: str, name: str, column: str, values: Sequence[str]) -> None:
    """These CHECK constraints are the only place the database knows the allowed values."""

    quoted = ", ".join(f"'{value}'" for value in values)
    with op.batch_alter_table(table) as batch:
        batch.drop_constraint(op.f(f"ck_{table}_{name}"), type_="check")
        batch.create_check_constraint(op.f(f"ck_{table}_{name}"), f"{column} IN ({quoted})")


def _key(table: str, column: str, target: str, ondelete: str) -> sa.ForeignKeyConstraint:
    referred = target.split(".")[0]
    return sa.ForeignKeyConstraint(
        [column], [target], name=op.f(f"fk_{table}_{column}_{referred}"), ondelete=ondelete
    )


def _timestamps() -> tuple[sa.Column, sa.Column]:
    return (
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def upgrade() -> None:
    _check("products", "product_type", "product_type", (*PRODUCT_TYPES, "MAKEUP"))
    _check("return_requests", "return_reason", "reason", (*RETURN_REASONS, *COSMETIC_REASONS))
    _check("supplier_offers", "currency_supported", "currency", ("CAD", "USD", "EUR"))
    op.add_column(
        "return_requests",
        sa.Column(
            "package_state",
            _enum("package_state", "UNOPENED", "OPENED", "SEAL_BROKEN"),
            nullable=True,
        ),
    )

    table = "cosmetic_profiles"
    op.create_table(
        table,
        sa.Column("id", ID, autoincrement=True, nullable=False),
        sa.Column("supplier_product_id", ID, nullable=False),
        sa.Column("inci", sa.Text(), nullable=False),
        sa.Column("manufacturer", sa.String(200), nullable=False),
        sa.Column("country_of_manufacture", sa.String(2), nullable=False),
        sa.Column("batch_number", sa.String(100), nullable=False),
        sa.Column("expires_on", sa.Date(), nullable=True),
        sa.Column("period_after_opening_months", sa.Integer(), nullable=True),
        sa.Column("responsible_person", sa.String(300), nullable=False),
        sa.Column("labeling", sa.Text(), nullable=False),
        sa.Column("claims", sa.Text(), nullable=False),
        sa.Column("restricted_shipping", sa.Boolean(), nullable=False),
        sa.Column("handling_notes", sa.String(500), nullable=False),
        *_timestamps(),
        _key(table, "supplier_product_id", "supplier_products.id", "CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table}")),
        sa.UniqueConstraint("supplier_product_id", name=op.f(f"uq_{table}_supplier_product_id")),
    )

    table = "cosmetic_documents"
    op.create_table(
        table,
        sa.Column("id", ID, autoincrement=True, nullable=False),
        sa.Column("supplier_product_id", ID, nullable=False),
        sa.Column(
            "kind",
            _enum(
                "cosmetic_document_kind",
                "SAFETY_ASSESSMENT",
                "PRODUCT_INFORMATION_FILE",
                "CPNP_NOTIFICATION",
                "HEALTH_CANADA_NOTIFICATION",
                "FDA_PRODUCT_LISTING",
                "LABEL_ARTWORK",
                "CERTIFICATE_OF_ANALYSIS",
                "SUPPLIER_DECLARATION",
            ),
            nullable=False,
        ),
        sa.Column("reference", sa.String(500), nullable=False),
        sa.Column("issued_on", sa.Date(), nullable=True),
        sa.Column("added_by_user_id", ID, nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        _key(table, "supplier_product_id", "supplier_products.id", "CASCADE"),
        _key(table, "added_by_user_id", "users.id", "SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table}")),
    )
    for column in ("supplier_product_id", "added_by_user_id"):
        op.create_index(op.f(f"ix_{table}_{column}"), table, [column])

    table = "cosmetic_market_reviews"
    op.create_table(
        table,
        sa.Column("id", ID, autoincrement=True, nullable=False),
        sa.Column("supplier_product_id", ID, nullable=False),
        sa.Column("market", _enum("cosmetic_market", "US", "CA", "EU"), nullable=False),
        sa.Column(
            "status",
            _enum("market_review_status", "PENDING_REVIEW", "APPROVED", "REJECTED"),
            nullable=False,
        ),
        sa.Column("notes", sa.String(500), nullable=False),
        sa.Column("reviewed_by_user_id", ID, nullable=True),
        sa.Column("reviewed_on", sa.Date(), nullable=True),
        *_timestamps(),
        _key(table, "supplier_product_id", "supplier_products.id", "CASCADE"),
        _key(table, "reviewed_by_user_id", "users.id", "SET NULL"),
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table}")),
        sa.UniqueConstraint(
            "supplier_product_id", "market", name=op.f(f"uq_{table}_supplier_product_id")
        ),
    )
    op.create_index(op.f(f"ix_{table}_reviewed_by_user_id"), table, ["reviewed_by_user_id"])


def downgrade() -> None:
    for table in ("cosmetic_market_reviews", "cosmetic_documents", "cosmetic_profiles"):
        op.drop_table(table)
    op.drop_column("return_requests", "package_state")
    _check("supplier_offers", "currency_supported", "currency", ("CAD", "USD"))
    _check("return_requests", "return_reason", "reason", RETURN_REASONS)
    _check("products", "product_type", "product_type", PRODUCT_TYPES)
