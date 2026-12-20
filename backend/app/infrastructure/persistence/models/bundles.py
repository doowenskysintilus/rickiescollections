"""Bundles, their components, and what suppliers can do about packaging.

BundlePricing and BundleDiscount of the specification are columns of `Bundle` (one price rule per
bundle). `BundleFulfillmentPlan` is in commerce.py, next to the order it belongs to.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.value_objects.statuses import (
    BundlePricing,
    BundleStatus,
    BundleType,
    PackagingCapability,
    PackagingStatus,
)
from app.infrastructure.persistence.base import Base
from app.infrastructure.persistence.columns import (
    SUPPLIER_CURRENCIES,
    IdMixin,
    TimestampMixin,
    currency_check,
    enum_type,
    fk,
    money,
)


class SupplierPackagingOption(IdMixin, TimestampMixin, Base):
    """One documented packaging capability. No row means: nobody knows."""

    __tablename__ = "supplier_packaging_options"
    __table_args__ = (
        UniqueConstraint("supplier_id", "capability"),
        currency_check(allowed=SUPPLIER_CURRENCIES),
    )

    supplier_id: Mapped[int] = fk("suppliers.id", ondelete="CASCADE", index=False)
    capability: Mapped[PackagingCapability] = mapped_column(
        enum_type(PackagingCapability, "packaging_capability")
    )
    status: Mapped[PackagingStatus] = mapped_column(enum_type(PackagingStatus, "packaging_status"))
    source_url: Mapped[str] = mapped_column(String(500), default="")
    evidence: Mapped[str] = mapped_column(String(500), default="")  # written confirmation
    verified_on: Mapped[date] = mapped_column(Date)
    minimum_quantity: Mapped[int | None] = mapped_column(Integer)
    unit_price: Mapped[Decimal | None] = money(nullable=True)
    setup_fee: Mapped[Decimal | None] = money(nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    production_days: Mapped[int | None] = mapped_column(Integer)
    dimensions: Mapped[str] = mapped_column(String(200), default="")
    materials: Mapped[str] = mapped_column(String(300), default="")
    colors: Mapped[str] = mapped_column(String(300), default="")
    destination_countries: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Product types the supplier agreed to handle: a jeweller does not pack makeup by default.
    product_types: Mapped[list[str]] = mapped_column(JSON, default=list)
    api_supported: Mapped[bool] = mapped_column(Boolean, default=False)
    instructions: Mapped[str] = mapped_column(Text, default="")  # manual processing


class Bundle(IdMixin, TimestampMixin, Base):
    __tablename__ = "bundles"
    __table_args__ = (
        currency_check(),
        CheckConstraint("fixed_price IS NULL OR fixed_price > 0", name="fixed_price_positive"),
        CheckConstraint("discount_percent >= 0 AND discount_percent < 100", name="discount_range"),
    )

    title: Mapped[str] = mapped_column(String(200))
    slug: Mapped[str] = mapped_column(String(140), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    # Shown on the English site. NULL: the French text is used.
    title_en: Mapped[str | None] = mapped_column(String(200))
    description_en: Mapped[str | None] = mapped_column(Text)
    image_url: Mapped[str | None] = mapped_column(String(500))
    bundle_type: Mapped[BundleType] = mapped_column(enum_type(BundleType, "bundle_type"))
    status: Mapped[BundleStatus] = mapped_column(
        enum_type(BundleStatus, "bundle_status"), default=BundleStatus.DRAFT
    )
    # Set: this supplier assembles one parcel. Null: virtual bundle, several parcels possible.
    assembly_supplier_id: Mapped[int | None] = fk("suppliers.id", nullable=True)
    currency: Mapped[str] = mapped_column(String(3), default="CAD")
    pricing: Mapped[BundlePricing] = mapped_column(enum_type(BundlePricing, "bundle_pricing"))
    fixed_price: Mapped[Decimal | None] = money(nullable=True)
    discount_percent: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("0"))
    destination_countries: Mapped[list[str]] = mapped_column(JSON, default=list)
    items: Mapped[list["BundleItem"]] = relationship(
        cascade="all, delete-orphan", order_by="BundleItem.position"
    )
    packaging: Mapped[list["BundlePackaging"]] = relationship(
        cascade="all, delete-orphan", order_by="BundlePackaging.id"
    )


class BundleItem(IdMixin, Base):
    """One place in the bundle. Customizable bundles offer several variants for it."""

    __tablename__ = "bundle_items"
    __table_args__ = (CheckConstraint("quantity > 0", name="quantity_positive"),)

    bundle_id: Mapped[int] = fk("bundles.id", ondelete="CASCADE")
    position: Mapped[int] = mapped_column(Integer)
    label: Mapped[str] = mapped_column(String(100), default="")
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    variants: Mapped[list["BundleVariant"]] = relationship(
        cascade="all, delete-orphan", order_by="BundleVariant.id"
    )


class BundleVariant(IdMixin, Base):
    __tablename__ = "bundle_variants"
    __table_args__ = (UniqueConstraint("bundle_item_id", "variant_id"),)

    bundle_item_id: Mapped[int] = fk("bundle_items.id", ondelete="CASCADE", index=False)
    variant_id: Mapped[int] = fk("product_variants.id", ondelete="CASCADE")


class BundlePackaging(IdMixin, Base):
    """A packaging option of a bundle and what the customer pays for it."""

    __tablename__ = "bundle_packaging"
    __table_args__ = (
        UniqueConstraint("bundle_id", "option_id"),
        CheckConstraint("price >= 0", name="price_non_negative"),
    )

    bundle_id: Mapped[int] = fk("bundles.id", ondelete="CASCADE", index=False)
    option_id: Mapped[int] = fk("supplier_packaging_options.id")
    label: Mapped[str] = mapped_column(String(100))
    price: Mapped[Decimal] = money(default=Decimal("0.00"))  # in the bundle's currency
    included: Mapped[bool] = mapped_column(Boolean, default=False)
    option: Mapped[SupplierPackagingOption] = relationship()
