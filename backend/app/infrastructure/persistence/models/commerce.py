"""Carts, orders, promotions, exchange rates and reviews."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.value_objects.statuses import OrderStatus
from app.infrastructure.persistence.base import Base
from app.infrastructure.persistence.columns import (
    IdMixin,
    TimestampMixin,
    currency_check,
    enum_type,
    fk,
    money,
    utcnow,
)


class Cart(IdMixin, TimestampMixin, Base):
    __tablename__ = "carts"
    __table_args__ = (currency_check(),)

    customer_id: Mapped[int | None] = fk("customers.id", ondelete="CASCADE", nullable=True)
    session_token: Mapped[str] = mapped_column(String(64), unique=True)
    currency: Mapped[str] = mapped_column(String(3), default="CAD")
    items: Mapped[list["CartItem"]] = relationship(cascade="all, delete-orphan")
    bundles: Mapped[list["CartBundle"]] = relationship(
        cascade="all, delete-orphan", order_by="CartBundle.id"
    )


class CartItem(IdMixin, TimestampMixin, Base):
    __tablename__ = "cart_items"
    __table_args__ = (
        UniqueConstraint("cart_id", "variant_id"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
    )

    cart_id: Mapped[int] = fk("carts.id", ondelete="CASCADE")
    variant_id: Mapped[int] = fk("product_variants.id", ondelete="CASCADE")
    quantity: Mapped[int] = mapped_column(Integer)


class CartBundle(IdMixin, TimestampMixin, Base):
    """One configured bundle. Its price and availability are recomputed on every read."""

    __tablename__ = "cart_bundles"
    __table_args__ = (CheckConstraint("quantity > 0", name="quantity_positive"),)

    cart_id: Mapped[int] = fk("carts.id", ondelete="CASCADE")
    bundle_id: Mapped[int] = fk("bundles.id", ondelete="CASCADE")
    quantity: Mapped[int] = mapped_column(Integer)
    variant_ids: Mapped[list[int]] = mapped_column(JSON, default=list)  # one per bundle item
    packaging_ids: Mapped[list[int]] = mapped_column(JSON, default=list)
    gift_message: Mapped[str] = mapped_column(String(300), default="")


class Promotion(IdMixin, TimestampMixin, Base):
    __tablename__ = "promotions"
    __table_args__ = (
        CheckConstraint("percent_off > 0 AND percent_off <= 100", name="percent_range"),
        CheckConstraint("ends_at > starts_at", name="valid_window"),
    )

    code: Mapped[str] = mapped_column(String(40), unique=True)
    percent_off: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    starts_at: Mapped[datetime] = mapped_column(DateTime)
    ends_at: Mapped[datetime] = mapped_column(DateTime)
    max_redemptions: Mapped[int | None] = mapped_column(Integer)
    redemption_count: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class Order(IdMixin, TimestampMixin, Base):
    """Totals and the shipping address are immutable snapshots taken at checkout."""

    __tablename__ = "orders"
    __table_args__ = (
        UniqueConstraint("customer_id", "idempotency_key"),
        Index("ix_orders_status_created", "status", "created_at"),
        currency_check(),
        CheckConstraint("total >= 0", name="total_non_negative"),
    )

    number: Mapped[str] = mapped_column(String(32), unique=True)
    customer_id: Mapped[int] = fk("customers.id")
    status: Mapped[OrderStatus] = mapped_column(
        enum_type(OrderStatus, "order_status"), default=OrderStatus.PENDING_PAYMENT
    )
    currency: Mapped[str] = mapped_column(String(3))
    subtotal: Mapped[Decimal] = money()
    discount_total: Mapped[Decimal] = money(default=Decimal("0.00"))
    shipping_total: Mapped[Decimal] = money(default=Decimal("0.00"))
    packaging_total: Mapped[Decimal] = money(default=Decimal("0.00"))
    tax_total: Mapped[Decimal] = money(default=Decimal("0.00"))
    total: Mapped[Decimal] = money()
    # Rates in force at purchase, {currency: rate into the order's}. NULL: an older order.
    exchange_rates: Mapped[dict[str, str] | None] = mapped_column(JSON)
    shipping_address: Mapped[dict[str, str]] = mapped_column(JSON)
    promotion_id: Mapped[int | None] = fk("promotions.id", ondelete="SET NULL", nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(80))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime)
    # Seller whose link led to the sale, with the rate at purchase. A refund lowers the amount.
    seller_id: Mapped[int | None] = fk("sellers.id", ondelete="SET NULL", nullable=True)
    commission_percent: Mapped[Decimal | None] = mapped_column(Numeric(5, 2))
    commission_amount: Mapped[Decimal | None] = money(nullable=True)
    items: Mapped[list["OrderItem"]] = relationship(cascade="all, delete-orphan")
    bundle_plans: Mapped[list["BundleFulfillmentPlan"]] = relationship(
        cascade="all, delete-orphan", order_by="BundleFulfillmentPlan.id"
    )


class OrderItem(IdMixin, Base):
    __tablename__ = "order_items"
    __table_args__ = (CheckConstraint("quantity > 0", name="quantity_positive"),)

    order_id: Mapped[int] = fk("orders.id", ondelete="CASCADE")
    variant_id: Mapped[int] = fk("product_variants.id")
    offer_id: Mapped[int] = fk("supplier_offers.id")
    sku: Mapped[str] = mapped_column(String(80))
    title: Mapped[str] = mapped_column(String(300))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[Decimal] = money()
    # Cost snapshot, in the supplier's currency, for margin reporting.
    unit_cost: Mapped[Decimal] = money()
    cost_currency: Mapped[str] = mapped_column(String(3))
    # What the supplier asked to ship one, same currency. NULL: an older order.
    unit_shipping: Mapped[Decimal | None] = money(nullable=True)
    # The seller's share of the whole line at purchase. NULL: no seller, or an older order.
    commission_amount: Mapped[Decimal | None] = money(nullable=True)
    # A bundle component: unit_price is its exact share of the bundle price.
    bundle_plan_id: Mapped[int | None] = fk(
        "bundle_fulfillment_plans.id", ondelete="SET NULL", nullable=True
    )
    bundle_plan: Mapped["BundleFulfillmentPlan | None"] = relationship()


class BundleFulfillmentPlan(IdMixin, Base):
    """How one purchased bundle must be prepared: a snapshot taken at checkout."""

    __tablename__ = "bundle_fulfillment_plans"
    __table_args__ = (CheckConstraint("quantity > 0", name="quantity_positive"),)

    order_id: Mapped[int] = fk("orders.id", ondelete="CASCADE")
    bundle_id: Mapped[int | None] = fk("bundles.id", ondelete="SET NULL", nullable=True)
    cart_bundle_id: Mapped[int] = mapped_column(Integer)  # cart line to clear once paid
    title: Mapped[str] = mapped_column(String(200))
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[Decimal] = money()
    packaging_price: Mapped[Decimal] = money(default=Decimal("0.00"))  # per bundle
    # Set only when one supplier assembles everything into one parcel.
    assembly_supplier_id: Mapped[int | None] = fk(
        "suppliers.id", ondelete="SET NULL", nullable=True
    )
    physical: Mapped[bool] = mapped_column(Boolean)
    parcels: Mapped[list[dict[str, object]]] = mapped_column(JSON, default=list)
    packaging: Mapped[list[dict[str, object]]] = mapped_column(JSON, default=list)
    gift_message: Mapped[str] = mapped_column(String(300), default="")


class ExchangeRate(IdMixin, Base):
    __tablename__ = "exchange_rates"
    __table_args__ = (
        UniqueConstraint("base_currency", "quote_currency", "effective_at"),
        CheckConstraint("rate > 0", name="rate_positive"),
    )

    base_currency: Mapped[str] = mapped_column(String(3))
    quote_currency: Mapped[str] = mapped_column(String(3))
    rate: Mapped[Decimal] = mapped_column(Numeric(18, 8))
    source: Mapped[str] = mapped_column(String(80))
    effective_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Review(IdMixin, TimestampMixin, Base):
    __tablename__ = "reviews"
    __table_args__ = (
        UniqueConstraint("product_id", "customer_id"),
        CheckConstraint("rating BETWEEN 1 AND 5", name="rating_range"),
    )

    product_id: Mapped[int] = fk("products.id", ondelete="CASCADE")
    customer_id: Mapped[int] = fk("customers.id", ondelete="CASCADE")
    rating: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(150), default="")
    body: Mapped[str] = mapped_column(Text, default="")
    is_approved: Mapped[bool] = mapped_column(Boolean, default=False)


class WishlistItem(IdMixin, TimestampMixin, Base):
    __tablename__ = "wishlist_items"
    __table_args__ = (UniqueConstraint("customer_id", "product_id"),)

    customer_id: Mapped[int] = fk("customers.id", ondelete="CASCADE")
    product_id: Mapped[int] = fk("products.id", ondelete="CASCADE")
