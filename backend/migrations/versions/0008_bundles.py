"""bundles: gift sets, supplier packaging options, bundle fulfillment plans

Revision ID: 0008
Revises: 0007
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008"
down_revision: str | None = "0007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
MONEY = sa.Numeric(12, 2)


def _enum(name: str, *values: str) -> sa.Enum:
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True, length=32)


def _id() -> sa.Column:
    return sa.Column("id", ID, autoincrement=True, nullable=False)


def _key(
    table: str, column: str, target: str, ondelete: str = "RESTRICT"
) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        [column], [f"{target}.id"], name=op.f(f"fk_{table}_{column}_{target}"), ondelete=ondelete
    )


def _pk(table: str) -> sa.PrimaryKeyConstraint:
    return sa.PrimaryKeyConstraint("id", name=op.f(f"pk_{table}"))


def _check(table: str, name: str, rule: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(rule, name=op.f(f"ck_{table}_{name}"))


def _timestamps() -> tuple[sa.Column, sa.Column]:
    return (
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )


def _index(table: str, *columns: str) -> None:
    for column in columns:
        op.create_index(op.f(f"ix_{table}_{column}"), table, [column])


def upgrade() -> None:
    table = "supplier_packaging_options"
    op.create_table(
        table,
        _id(),
        sa.Column("supplier_id", ID, nullable=False),
        sa.Column(
            "capability",
            _enum(
                "packaging_capability",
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
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            _enum("packaging_status", "ADVERTISED", "CONFIRMED", "NOT_OFFERED"),
            nullable=False,
        ),
        sa.Column("source_url", sa.String(500), nullable=False),
        sa.Column("evidence", sa.String(500), nullable=False),
        sa.Column("verified_on", sa.Date(), nullable=False),
        sa.Column("minimum_quantity", sa.Integer(), nullable=True),
        sa.Column("unit_price", MONEY, nullable=True),
        sa.Column("setup_fee", MONEY, nullable=True),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("production_days", sa.Integer(), nullable=True),
        sa.Column("dimensions", sa.String(200), nullable=False),
        sa.Column("materials", sa.String(300), nullable=False),
        sa.Column("colors", sa.String(300), nullable=False),
        sa.Column("destination_countries", sa.JSON(), nullable=False),
        sa.Column("product_types", sa.JSON(), nullable=False),
        sa.Column("api_supported", sa.Boolean(), nullable=False),
        sa.Column("instructions", sa.Text(), nullable=False),
        *_timestamps(),
        _check(table, "currency_supported", "currency IN ('CAD', 'USD', 'EUR')"),
        _key(table, "supplier_id", "suppliers", "CASCADE"),
        _pk(table),
        sa.UniqueConstraint("supplier_id", "capability", name=op.f(f"uq_{table}_supplier_id")),
    )

    table = "bundles"
    op.create_table(
        table,
        _id(),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("slug", sa.String(140), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("image_url", sa.String(500), nullable=True),
        sa.Column(
            "bundle_type",
            _enum(
                "bundle_type",
                "SINGLE_SUPPLIER_PHYSICAL_BUNDLE",
                "MULTI_SUPPLIER_VIRTUAL_BUNDLE",
                "CUSTOMIZABLE_BUNDLE",
                "GIFT_SET",
                "SUBSCRIPTION_BOX",
            ),
            nullable=False,
        ),
        sa.Column(
            "status", _enum("bundle_status", "DRAFT", "ACTIVE", "DISABLED"), nullable=False
        ),
        sa.Column("assembly_supplier_id", ID, nullable=True),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("pricing", _enum("bundle_pricing", "FIXED", "PERCENT_OFF"), nullable=False),
        sa.Column("fixed_price", MONEY, nullable=True),
        sa.Column("discount_percent", sa.Numeric(5, 2), nullable=False),
        sa.Column("destination_countries", sa.JSON(), nullable=False),
        *_timestamps(),
        _check(table, "currency_supported", "currency IN ('CAD', 'USD')"),
        _check(table, "fixed_price_positive", "fixed_price IS NULL OR fixed_price > 0"),
        _check(table, "discount_range", "discount_percent >= 0 AND discount_percent < 100"),
        _key(table, "assembly_supplier_id", "suppliers"),
        _pk(table),
        sa.UniqueConstraint("slug", name=op.f(f"uq_{table}_slug")),
    )
    _index(table, "assembly_supplier_id")

    table = "bundle_items"
    op.create_table(
        table,
        _id(),
        sa.Column("bundle_id", ID, nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("label", sa.String(100), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        _check(table, "quantity_positive", "quantity > 0"),
        _key(table, "bundle_id", "bundles", "CASCADE"),
        _pk(table),
    )
    _index(table, "bundle_id")

    table = "bundle_variants"
    op.create_table(
        table,
        _id(),
        sa.Column("bundle_item_id", ID, nullable=False),
        sa.Column("variant_id", ID, nullable=False),
        _key(table, "bundle_item_id", "bundle_items", "CASCADE"),
        _key(table, "variant_id", "product_variants", "CASCADE"),
        _pk(table),
        sa.UniqueConstraint("bundle_item_id", "variant_id", name=op.f(f"uq_{table}_bundle_item_id")),
    )
    _index(table, "variant_id")

    table = "bundle_packaging"
    op.create_table(
        table,
        _id(),
        sa.Column("bundle_id", ID, nullable=False),
        sa.Column("option_id", ID, nullable=False),
        sa.Column("label", sa.String(100), nullable=False),
        sa.Column("price", MONEY, nullable=False),
        sa.Column("included", sa.Boolean(), nullable=False),
        _check(table, "price_non_negative", "price >= 0"),
        _key(table, "bundle_id", "bundles", "CASCADE"),
        _key(table, "option_id", "supplier_packaging_options"),
        _pk(table),
        sa.UniqueConstraint("bundle_id", "option_id", name=op.f(f"uq_{table}_bundle_id")),
    )
    _index(table, "option_id")

    table = "cart_bundles"
    op.create_table(
        table,
        _id(),
        sa.Column("cart_id", ID, nullable=False),
        sa.Column("bundle_id", ID, nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("variant_ids", sa.JSON(), nullable=False),
        sa.Column("packaging_ids", sa.JSON(), nullable=False),
        sa.Column("gift_message", sa.String(300), nullable=False),
        *_timestamps(),
        _check(table, "quantity_positive", "quantity > 0"),
        _key(table, "cart_id", "carts", "CASCADE"),
        _key(table, "bundle_id", "bundles", "CASCADE"),
        _pk(table),
    )
    _index(table, "cart_id", "bundle_id")

    table = "bundle_fulfillment_plans"
    op.create_table(
        table,
        _id(),
        sa.Column("order_id", ID, nullable=False),
        sa.Column("bundle_id", ID, nullable=True),
        sa.Column("cart_bundle_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price", MONEY, nullable=False),
        sa.Column("packaging_price", MONEY, nullable=False),
        sa.Column("assembly_supplier_id", ID, nullable=True),
        sa.Column("physical", sa.Boolean(), nullable=False),
        sa.Column("parcels", sa.JSON(), nullable=False),
        sa.Column("packaging", sa.JSON(), nullable=False),
        sa.Column("gift_message", sa.String(300), nullable=False),
        _check(table, "quantity_positive", "quantity > 0"),
        _key(table, "order_id", "orders", "CASCADE"),
        _key(table, "bundle_id", "bundles", "SET NULL"),
        _key(table, "assembly_supplier_id", "suppliers", "SET NULL"),
        _pk(table),
    )
    _index(table, "order_id", "bundle_id", "assembly_supplier_id")

    # The default fills existing orders; the application always writes the value.
    with op.batch_alter_table("orders") as batch:
        batch.add_column(sa.Column("packaging_total", MONEY, nullable=False, server_default="0"))
    with op.batch_alter_table("order_items") as batch:
        batch.add_column(sa.Column("bundle_plan_id", ID, nullable=True))
        batch.create_foreign_key(
            op.f("fk_order_items_bundle_plan_id_bundle_fulfillment_plans"),
            "bundle_fulfillment_plans",
            ["bundle_plan_id"],
            ["id"],
            ondelete="SET NULL",
        )
        batch.create_index(op.f("ix_order_items_bundle_plan_id"), ["bundle_plan_id"])


def downgrade() -> None:
    with op.batch_alter_table("order_items") as batch:
        # MySQL needs the index while the foreign key exists: the key goes first.
        batch.drop_constraint(
            op.f("fk_order_items_bundle_plan_id_bundle_fulfillment_plans"), type_="foreignkey"
        )
        batch.drop_index(op.f("ix_order_items_bundle_plan_id"))
        batch.drop_column("bundle_plan_id")
    with op.batch_alter_table("orders") as batch:
        batch.drop_column("packaging_total")
    for table in (
        "bundle_fulfillment_plans",
        "cart_bundles",
        "bundle_packaging",
        "bundle_variants",
        "bundle_items",
        "bundles",
        "supplier_packaging_options",
    ):
        op.drop_table(table)
