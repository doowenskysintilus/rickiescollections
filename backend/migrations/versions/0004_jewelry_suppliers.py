"""jewelry suppliers: sync state, quality evidence, return policies and claims

Revision ID: 0004
Revises: 0003
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
OLD_TYPES = ("HUMAN_HAIR", "SYNTHETIC_HAIR", "HAIRCARE", "ACCESSORY", "STYLING_TOOL")


def _enum(name: str, *values: str) -> sa.Enum:
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True, length=32)


def _product_types(*values: str) -> None:
    """The CHECK constraint is the only place MySQL knows the allowed types."""

    quoted = ", ".join(f"'{value}'" for value in values)
    with op.batch_alter_table("products") as batch:
        batch.drop_constraint(op.f("ck_products_product_type"), type_="check")
        batch.create_check_constraint(
            op.f("ck_products_product_type"), f"product_type IN ({quoted})"
        )


def _key(table: str, column: str, target: str, ondelete: str) -> sa.ForeignKeyConstraint:
    referred = target.split(".")[0]
    return sa.ForeignKeyConstraint(
        [column], [target], name=op.f(f"fk_{table}_{column}_{referred}"), ondelete=ondelete
    )


def _table(name: str, *items: sa.Column | sa.Constraint) -> None:
    op.create_table(
        name,
        sa.Column("id", ID, autoincrement=True, nullable=False),
        *items,
        sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{name}")),
    )


def _timestamps() -> tuple[sa.Column, sa.Column]:
    return (
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def upgrade() -> None:
    _product_types(*OLD_TYPES, "JEWELRY")

    for column in (
        sa.Column("connection_ok", sa.Boolean(), nullable=True),
        sa.Column("connection_tested_at", sa.DateTime(), nullable=True),
        sa.Column("last_sync_at", sa.DateTime(), nullable=True),
        sa.Column("last_sync_error", sa.String(500), nullable=True),
    ):
        op.add_column("suppliers", column)
    for column in (
        sa.Column("option_label", sa.String(100), nullable=False, server_default=""),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("material_claim", sa.String(100), nullable=False, server_default=""),
        sa.Column("finish", sa.String(100), nullable=False, server_default=""),
        sa.Column("cost", sa.Numeric(12, 2), nullable=True),
        sa.Column("currency", sa.String(3), nullable=True),
        sa.Column("in_stock", sa.Boolean(), nullable=True),
        sa.Column("image_urls", sa.JSON(), nullable=True),
        sa.Column("specifications", sa.JSON(), nullable=True),
    ):
        op.add_column("supplier_products", column)
    op.add_column("supplier_orders", sa.Column("payment_url", sa.String(500), nullable=True))

    table = "supplier_sync_logs"
    _table(
        table,
        sa.Column("supplier_id", ID, nullable=False),
        sa.Column("operation", sa.String(30), nullable=False),
        sa.Column("succeeded", sa.Boolean(), nullable=False),
        sa.Column("message", sa.String(500), nullable=False),
        sa.Column("item_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        _key(table, "supplier_id", "suppliers.id", "CASCADE"),
    )
    op.create_index("ix_sync_logs_supplier_created", table, ["supplier_id", "created_at"])

    table = "jewelry_quality_documents"
    _table(
        table,
        sa.Column("supplier_product_id", ID, nullable=False),
        sa.Column(
            "kind",
            _enum(
                "quality_document_kind",
                "MATERIAL_DECLARATION",
                "SILVER_925_CERTIFICATE",
                "LAB_REPORT",
                "NICKEL_RELEASE",
                "LEAD_CADMIUM",
                "SUPPLIER_DOCUMENT",
            ),
            nullable=False,
        ),
        sa.Column("reference", sa.String(500), nullable=False),
        sa.Column("batch_reference", sa.String(100), nullable=True),
        sa.Column("issued_on", sa.Date(), nullable=True),
        sa.Column("added_by_user_id", ID, nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        _key(table, "supplier_product_id", "supplier_products.id", "CASCADE"),
        _key(table, "added_by_user_id", "users.id", "SET NULL"),
    )
    for column in ("supplier_product_id", "added_by_user_id"):
        op.create_index(op.f(f"ix_{table}_{column}"), table, [column])

    table = "jewelry_quality_verifications"
    _table(
        table,
        sa.Column("supplier_product_id", ID, nullable=False),
        sa.Column(
            "status",
            _enum(
                "quality_status",
                "PENDING_VERIFICATION",
                "DOCUMENTATION_RECEIVED",
                "VERIFIED",
                "REJECTED",
            ),
            nullable=False,
        ),
        sa.Column("notes", sa.String(500), nullable=False),
        sa.Column("reviewed_by_user_id", ID, nullable=True),
        sa.Column("verified_on", sa.Date(), nullable=True),
        *_timestamps(),
        _key(table, "supplier_product_id", "supplier_products.id", "CASCADE"),
        _key(table, "reviewed_by_user_id", "users.id", "SET NULL"),
        sa.UniqueConstraint("supplier_product_id", name=op.f(f"uq_{table}_supplier_product_id")),
    )
    op.create_index(op.f(f"ix_{table}_reviewed_by_user_id"), table, ["reviewed_by_user_id"])

    table = "supplier_return_policies"
    _table(
        table,
        sa.Column("supplier_id", ID, nullable=False),
        sa.Column("defect_claim_days", sa.Integer(), nullable=True),
        sa.Column("wrong_item_claim_days", sa.Integer(), nullable=True),
        sa.Column("lost_parcel_claim_days", sa.Integer(), nullable=True),
        sa.Column("change_of_mind_days", sa.Integer(), nullable=True),
        sa.Column("return_shipping", sa.String(300), nullable=False),
        sa.Column("refund_conditions", sa.String(500), nullable=False),
        sa.Column("replacement_conditions", sa.String(500), nullable=False),
        sa.Column("required_evidence", sa.String(300), nullable=False),
        sa.Column("source_url", sa.String(500), nullable=False),
        *_timestamps(),
        _key(table, "supplier_id", "suppliers.id", "CASCADE"),
        sa.UniqueConstraint("supplier_id", name=op.f(f"uq_{table}_supplier_id")),
    )

    table = "return_requests"
    _table(
        table,
        sa.Column("order_item_id", ID, nullable=False),
        sa.Column(
            "reason",
            _enum("return_reason", "DEFECT", "WRONG_ITEM", "DAMAGED", "LOST", "CHANGE_OF_MIND"),
            nullable=False,
        ),
        sa.Column("description", sa.String(1000), nullable=False),
        sa.Column("evidence_urls", sa.JSON(), nullable=False),
        sa.Column(
            "status", _enum("return_status", "REQUESTED", "APPROVED", "REJECTED"), nullable=False
        ),
        sa.Column("within_deadline", sa.Boolean(), nullable=True),
        sa.Column("resolution", _enum("return_resolution", "REFUND", "REPLACEMENT"), nullable=True),
        sa.Column("reviewed_by_user_id", ID, nullable=True),
        sa.Column("reviewed_at", sa.DateTime(), nullable=True),
        *_timestamps(),
        _key(table, "order_item_id", "order_items.id", "CASCADE"),
        _key(table, "reviewed_by_user_id", "users.id", "SET NULL"),
        sa.UniqueConstraint("order_item_id", name=op.f(f"uq_{table}_order_item_id")),
    )
    op.create_index(op.f(f"ix_{table}_reviewed_by_user_id"), table, ["reviewed_by_user_id"])


def downgrade() -> None:
    for table in (
        "return_requests",
        "supplier_return_policies",
        "jewelry_quality_verifications",
        "jewelry_quality_documents",
        "supplier_sync_logs",
    ):
        op.drop_table(table)
    op.drop_column("supplier_orders", "payment_url")
    for column in (
        "specifications",
        "image_urls",
        "in_stock",
        "currency",
        "cost",
        "finish",
        "material_claim",
        "description",
        "option_label",
    ):
        op.drop_column("supplier_products", column)
    for column in ("last_sync_error", "last_sync_at", "connection_tested_at", "connection_ok"):
        op.drop_column("suppliers", column)
    _product_types(*OLD_TYPES)
