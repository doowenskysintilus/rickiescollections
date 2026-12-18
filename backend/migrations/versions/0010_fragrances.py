"""fragrances: product type, olfactory record, volume, barcode, weight and dimensions

Revision ID: 0010
Revises: 0009
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010"
down_revision: str | None = "0009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

ID = sa.BigInteger().with_variant(sa.Integer(), "sqlite")
TABLE = "fragrance_profiles"
PRODUCT_TYPES = (
    "HUMAN_HAIR",
    "SYNTHETIC_HAIR",
    "HAIRCARE",
    "ACCESSORY",
    "STYLING_TOOL",
    "JEWELRY",
    "MAKEUP",
)
MEASURES = {
    "volume_ml": sa.Numeric(6, 1),
    "gtin": sa.String(14),
    "weight_g": sa.Integer(),
    "length_mm": sa.Integer(),
    "width_mm": sa.Integer(),
    "height_mm": sa.Integer(),
}


def _enum(name: str, *values: str) -> sa.Enum:
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True, length=32)


def _product_types(values: Sequence[str]) -> None:
    quoted = ", ".join(f"'{value}'" for value in values)
    name = op.f("ck_products_product_type")
    with op.batch_alter_table("products") as batch:
        batch.drop_constraint(name, type_="check")
        batch.create_check_constraint(name, f"product_type IN ({quoted})")


def upgrade() -> None:
    _product_types((*PRODUCT_TYPES, "FRAGRANCE"))
    for name, kind in MEASURES.items():
        op.add_column("product_variants", sa.Column(name, kind, nullable=True))
    op.create_table(
        TABLE,
        sa.Column("id", ID, autoincrement=True, nullable=False),
        sa.Column("product_id", ID, nullable=False),
        sa.Column(
            "audience", _enum("fragrance_audience", "WOMEN", "MEN", "UNISEX"), nullable=True
        ),
        sa.Column(
            "concentration",
            _enum(
                "fragrance_concentration",
                "EXTRAIT",
                "EAU_DE_PARFUM",
                "EAU_DE_TOILETTE",
                "EAU_DE_COLOGNE",
                "BODY_MIST",
                "HAIR_MIST",
                "SCENTED_SPRAY",
                "SCENTED_DEODORANT",
            ),
            nullable=True,
        ),
        sa.Column(
            "family",
            _enum(
                "fragrance_family",
                "FLORAL",
                "FRUITY",
                "WOODY",
                "FRESH",
                "SPICY",
                "ORIENTAL",
                "GOURMAND",
            ),
            nullable=True,
        ),
        sa.Column(
            "intensity",
            _enum("fragrance_intensity", "LIGHT", "MODERATE", "STRONG"),
            nullable=True,
        ),
        *(
            sa.Column(name, sa.JSON(), nullable=False)
            for name in ("top_notes", "heart_notes", "base_notes", "occasions", "seasons")
        ),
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
    # Refused while a perfume exists: delete it first.
    _product_types(PRODUCT_TYPES)
    op.drop_table(TABLE)
    for name in MEASURES:
        op.drop_column("product_variants", name)
