"""Suppliers, credentials, capabilities, supplier products, offers and inventory."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.value_objects.statuses import (
    CosmeticDocumentKind,
    Market,
    MarketReviewStatus,
    QualityDocumentKind,
    QualityStatus,
    ShippingStatus,
    SupplierStatus,
)
from app.infrastructure.persistence.base import Base
from app.infrastructure.persistence.columns import (
    SUPPLIER_CURRENCIES,
    BigIntId,
    IdMixin,
    SoftDeleteMixin,
    TimestampMixin,
    currency_check,
    enum_type,
    fk,
    money,
    utcnow,
)


class Supplier(IdMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "suppliers"

    name: Mapped[str] = mapped_column(String(150), unique=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    adapter_key: Mapped[str] = mapped_column(String(50))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    routing_priority: Mapped[int] = mapped_column(Integer, default=100)
    # Null until a real call to the supplier has been attempted.
    connection_ok: Mapped[bool | None] = mapped_column(Boolean)
    connection_tested_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_sync_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_sync_error: Mapped[str | None] = mapped_column(String(500))
    capabilities: Mapped[list["SupplierCapability"]] = relationship(cascade="all, delete-orphan")


class SupplierProfile(IdMixin, TimestampMixin, Base):
    """What the supplier itself states, and our decision. Empty means not known."""

    __tablename__ = "supplier_profiles"
    __table_args__ = (UniqueConstraint("supplier_id"),)

    supplier_id: Mapped[int] = fk("suppliers.id", ondelete="CASCADE", index=False)
    website: Mapped[str] = mapped_column(String(500), default="")
    country: Mapped[str] = mapped_column(String(2), default="")
    warehouses: Mapped[str] = mapped_column(String(300), default="")
    delivery_countries: Mapped[list[str]] = mapped_column(JSON, default=list)
    brands: Mapped[str] = mapped_column(Text, default="")
    product_types: Mapped[list[str]] = mapped_column(JSON, default=list)
    handling_time: Mapped[str] = mapped_column(String(200), default="")
    shipping_time: Mapped[str] = mapped_column(String(200), default="")
    shipping_fees: Mapped[str] = mapped_column(String(300), default="")
    dropshipping_policy: Mapped[str] = mapped_column(Text, default="")
    access_fees: Mapped[str] = mapped_column(String(300), default="")
    api_docs_url: Mapped[str] = mapped_column(String(500), default="")
    api_authentication: Mapped[str] = mapped_column(String(300), default="")
    api_limits: Mapped[str] = mapped_column(String(300), default="")
    notes: Mapped[str] = mapped_column(Text, default="")
    read_on: Mapped[date | None] = mapped_column(Date)  # when these facts were checked
    status: Mapped[SupplierStatus] = mapped_column(
        enum_type(SupplierStatus, "supplier_status"), default=SupplierStatus.NOT_VERIFIED
    )
    evidence: Mapped[str] = mapped_column(String(500), default="")
    reviewed_by_user_id: Mapped[int | None] = fk("users.id", ondelete="SET NULL", nullable=True)
    reviewed_on: Mapped[date | None] = mapped_column(Date)


class SupplierCredential(IdMixin, TimestampMixin, Base):
    """Only ciphertext is stored; see CredentialCipher."""

    __tablename__ = "supplier_credentials"
    __table_args__ = (UniqueConstraint("supplier_id", "name"),)

    supplier_id: Mapped[int] = fk("suppliers.id", ondelete="CASCADE")
    name: Mapped[str] = mapped_column(String(80))
    ciphertext: Mapped[bytes] = mapped_column(LargeBinary(4096))


class SupplierCapability(IdMixin, Base):
    __tablename__ = "supplier_capabilities"
    __table_args__ = (UniqueConstraint("supplier_id", "capability"),)

    supplier_id: Mapped[int] = fk("suppliers.id", ondelete="CASCADE")
    capability: Mapped[str] = mapped_column(String(60))
    configuration: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)


class SupplierProduct(IdMixin, TimestampMixin, Base):
    """Raw imported item, kept apart from the curated catalog."""

    __tablename__ = "supplier_products"
    __table_args__ = (UniqueConstraint("supplier_id", "supplier_sku"),)

    supplier_id: Mapped[int] = fk("suppliers.id", ondelete="CASCADE")
    supplier_sku: Mapped[str] = mapped_column(String(100))
    external_id: Mapped[str | None] = mapped_column(String(150))
    title: Mapped[str] = mapped_column(String(300))
    raw_payload: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime)
    option_label: Mapped[str] = mapped_column(String(100), default="", server_default="")
    description: Mapped[str | None] = mapped_column(Text)
    # What the supplier claims. It proves nothing until a verification says so.
    material_claim: Mapped[str] = mapped_column(String(100), default="", server_default="")
    finish: Mapped[str] = mapped_column(String(100), default="", server_default="")
    cost: Mapped[Decimal | None] = money(nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3))
    in_stock: Mapped[bool | None] = mapped_column(Boolean)
    image_urls: Mapped[list[str] | None] = mapped_column(JSON, default=list)
    specifications: Mapped[dict[str, str] | None] = mapped_column(JSON, default=dict)
    verification: Mapped["QualityVerification | None"] = relationship(cascade="all, delete-orphan")


class SupplierOffer(IdMixin, TimestampMixin, Base):
    """One supplier's ability to fulfil one variant. A variant may have many offers."""

    __tablename__ = "supplier_offers"
    __table_args__ = (
        UniqueConstraint("variant_id", "supplier_product_id"),
        currency_check(allowed=SUPPLIER_CURRENCIES),
        CheckConstraint("cost >= 0", name="cost_non_negative"),
        CheckConstraint("shipping_cost >= 0", name="shipping_cost_non_negative"),
        CheckConstraint("stock_quantity >= 0", name="stock_non_negative"),
    )

    variant_id: Mapped[int] = fk("product_variants.id", ondelete="CASCADE")
    supplier_product_id: Mapped[int] = fk("supplier_products.id", ondelete="CASCADE")
    cost: Mapped[Decimal] = money()
    shipping_cost: Mapped[Decimal] = money(default=Decimal("0.00"))
    currency: Mapped[str] = mapped_column(String(3))
    stock_quantity: Mapped[int] = mapped_column(Integer, default=0)
    destination_countries: Mapped[list[str]] = mapped_column(JSON, default=list)
    ships_from_country: Mapped[str | None] = mapped_column(String(2))
    delivery_days_min: Mapped[int | None] = mapped_column(Integer)
    delivery_days_max: Mapped[int | None] = mapped_column(Integer)
    is_preferred: Mapped[bool] = mapped_column(Boolean, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    supplier_product: Mapped[SupplierProduct] = relationship()


class ShippingReview(IdMixin, TimestampMixin, Base):
    """How a supplier item may travel, as its supplier stated it in writing. One per item."""

    __tablename__ = "shipping_reviews"

    supplier_product_id: Mapped[int] = mapped_column(
        BigIntId, ForeignKey("supplier_products.id", ondelete="CASCADE"), unique=True
    )
    status: Mapped[ShippingStatus] = mapped_column(
        enum_type(ShippingStatus, "shipping_status"), default=ShippingStatus.REVIEW_REQUIRED
    )
    transport_class: Mapped[str] = mapped_column(String(120), default="")  # e.g. UN1266, class 3
    contains_alcohol: Mapped[bool | None] = mapped_column(Boolean)
    safety_sheet: Mapped[str] = mapped_column(String(500), default="")  # link or reference
    # None: not stated, which never means yes.
    air_allowed: Mapped[bool | None] = mapped_column(Boolean)
    carriers: Mapped[list[str]] = mapped_column(JSON, default=list)
    carrier_restrictions: Mapped[str] = mapped_column(Text, default="")
    countries: Mapped[list[str]] = mapped_column(JSON, default=list)
    excluded_regions: Mapped[list[str]] = mapped_column(JSON, default=list)  # QC, NU, HI...
    packaging: Mapped[str] = mapped_column(Text, default="")
    documents: Mapped[str] = mapped_column(Text, default="")
    customs_restrictions: Mapped[str] = mapped_column(Text, default="")
    evidence: Mapped[str] = mapped_column(String(500), default="")
    reviewed_by_user_id: Mapped[int | None] = fk("users.id", ondelete="SET NULL", nullable=True)
    reviewed_on: Mapped[date | None] = mapped_column(Date)


class InventorySnapshot(IdMixin, Base):
    __tablename__ = "inventory_snapshots"
    __table_args__ = (Index("ix_inventory_offer_captured", "offer_id", "captured_at"),)

    offer_id: Mapped[int] = fk("supplier_offers.id", ondelete="CASCADE", index=False)
    stock_quantity: Mapped[int] = mapped_column(Integer)
    cost: Mapped[Decimal] = money()
    captured_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SupplierSyncLog(IdMixin, Base):
    __tablename__ = "supplier_sync_logs"
    __table_args__ = (Index("ix_sync_logs_supplier_created", "supplier_id", "created_at"),)

    supplier_id: Mapped[int] = fk("suppliers.id", ondelete="CASCADE", index=False)
    operation: Mapped[str] = mapped_column(String(30))
    succeeded: Mapped[bool] = mapped_column(Boolean)
    message: Mapped[str] = mapped_column(String(500), default="")
    item_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class QualityDocument(IdMixin, Base):
    __tablename__ = "jewelry_quality_documents"

    supplier_product_id: Mapped[int] = fk("supplier_products.id", ondelete="CASCADE")
    kind: Mapped[QualityDocumentKind] = mapped_column(
        enum_type(QualityDocumentKind, "quality_document_kind")
    )
    reference: Mapped[str] = mapped_column(String(500))
    batch_reference: Mapped[str | None] = mapped_column(String(100))
    issued_on: Mapped[date | None] = mapped_column(Date)
    added_by_user_id: Mapped[int | None] = fk("users.id", ondelete="SET NULL", nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class QualityVerification(IdMixin, TimestampMixin, Base):
    __tablename__ = "jewelry_quality_verifications"
    __table_args__ = (UniqueConstraint("supplier_product_id"),)

    supplier_product_id: Mapped[int] = fk("supplier_products.id", ondelete="CASCADE", index=False)
    status: Mapped[QualityStatus] = mapped_column(
        enum_type(QualityStatus, "quality_status"), default=QualityStatus.PENDING_VERIFICATION
    )
    notes: Mapped[str] = mapped_column(String(500), default="")
    reviewed_by_user_id: Mapped[int | None] = fk("users.id", ondelete="SET NULL", nullable=True)
    verified_on: Mapped[date | None] = mapped_column(Date)


class CosmeticProfile(IdMixin, TimestampMixin, Base):
    """What is documented about one supplier cosmetic item. Empty means not documented."""

    __tablename__ = "cosmetic_profiles"
    __table_args__ = (UniqueConstraint("supplier_product_id"),)

    supplier_product_id: Mapped[int] = fk("supplier_products.id", ondelete="CASCADE", index=False)
    inci: Mapped[str] = mapped_column(Text, default="")  # full ingredient list, as labelled
    manufacturer: Mapped[str] = mapped_column(String(200), default="")
    country_of_manufacture: Mapped[str] = mapped_column(String(2), default="")
    batch_number: Mapped[str] = mapped_column(String(100), default="")
    expires_on: Mapped[date | None] = mapped_column(Date)
    period_after_opening_months: Mapped[int | None] = mapped_column(Integer)
    responsible_person: Mapped[str] = mapped_column(String(300), default="")  # EU RP / importer
    labeling: Mapped[str] = mapped_column(Text, default="")
    claims: Mapped[str] = mapped_column(Text, default="")  # marketing claims, as provided
    restricted_shipping: Mapped[bool] = mapped_column(Boolean, default=False)
    handling_notes: Mapped[str] = mapped_column(String(500), default="")


class CosmeticDocument(IdMixin, Base):
    __tablename__ = "cosmetic_documents"

    supplier_product_id: Mapped[int] = fk("supplier_products.id", ondelete="CASCADE")
    kind: Mapped[CosmeticDocumentKind] = mapped_column(
        enum_type(CosmeticDocumentKind, "cosmetic_document_kind")
    )
    reference: Mapped[str] = mapped_column(String(500))
    issued_on: Mapped[date | None] = mapped_column(Date)
    added_by_user_id: Mapped[int | None] = fk("users.id", ondelete="SET NULL", nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class CosmeticMarketReview(IdMixin, TimestampMixin, Base):
    """A person's decision that an item may be sold in one market."""

    __tablename__ = "cosmetic_market_reviews"
    __table_args__ = (UniqueConstraint("supplier_product_id", "market"),)

    supplier_product_id: Mapped[int] = fk("supplier_products.id", ondelete="CASCADE", index=False)
    market: Mapped[Market] = mapped_column(enum_type(Market, "cosmetic_market"))
    status: Mapped[MarketReviewStatus] = mapped_column(
        enum_type(MarketReviewStatus, "market_review_status"),
        default=MarketReviewStatus.PENDING_REVIEW,
    )
    notes: Mapped[str] = mapped_column(String(500), default="")
    reviewed_by_user_id: Mapped[int | None] = fk("users.id", ondelete="SET NULL", nullable=True)
    reviewed_on: Mapped[date | None] = mapped_column(Date)


class SupplierReturnPolicy(IdMixin, TimestampMixin, Base):
    """What one supplier actually accepts; a null deadline means it is not known."""

    __tablename__ = "supplier_return_policies"
    __table_args__ = (UniqueConstraint("supplier_id"),)

    supplier_id: Mapped[int] = fk("suppliers.id", ondelete="CASCADE", index=False)
    defect_claim_days: Mapped[int | None] = mapped_column(Integer)
    wrong_item_claim_days: Mapped[int | None] = mapped_column(Integer)
    lost_parcel_claim_days: Mapped[int | None] = mapped_column(Integer)
    change_of_mind_days: Mapped[int | None] = mapped_column(Integer)
    return_shipping: Mapped[str] = mapped_column(String(300), default="")
    refund_conditions: Mapped[str] = mapped_column(String(500), default="")
    replacement_conditions: Mapped[str] = mapped_column(String(500), default="")
    required_evidence: Mapped[str] = mapped_column(String(300), default="")
    source_url: Mapped[str] = mapped_column(String(500), default="")
