"""Supplier sub-orders, shipments and tracking events."""

from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, DateTime, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.value_objects.statuses import (
    PackageState,
    ReturnReason,
    ReturnResolution,
    ReturnStatus,
    ShipmentStatus,
    SupplierOrderStatus,
)
from app.infrastructure.persistence.base import Base
from app.infrastructure.persistence.columns import IdMixin, TimestampMixin, enum_type, fk


class SupplierOrder(IdMixin, TimestampMixin, Base):
    """The (order, supplier) unique constraint is the last line against duplicate purchases."""

    __tablename__ = "supplier_orders"
    __table_args__ = (
        UniqueConstraint("order_id", "supplier_id"),
        UniqueConstraint("supplier_id", "external_order_id"),
        Index("ix_supplier_orders_status_retry", "status", "next_attempt_at"),
    )

    order_id: Mapped[int] = fk("orders.id")
    supplier_id: Mapped[int] = fk("suppliers.id")
    status: Mapped[SupplierOrderStatus] = mapped_column(
        enum_type(SupplierOrderStatus, "supplier_order_status"),
        default=SupplierOrderStatus.PENDING,
    )
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True)
    external_order_id: Mapped[str | None] = mapped_column(String(150))
    # Some suppliers return a link the operator must pay before anything ships.
    payment_url: Mapped[str | None] = mapped_column(String(500))
    attempt_count: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_error: Mapped[str | None] = mapped_column(String(500))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime)
    items: Mapped[list["SupplierOrderItem"]] = relationship(cascade="all, delete-orphan")
    shipments: Mapped[list["Shipment"]] = relationship(cascade="all, delete-orphan")


class SupplierOrderItem(IdMixin, Base):
    __tablename__ = "supplier_order_items"
    __table_args__ = (
        UniqueConstraint("order_item_id"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
    )

    supplier_order_id: Mapped[int] = fk("supplier_orders.id", ondelete="CASCADE")
    order_item_id: Mapped[int] = fk("order_items.id", ondelete="CASCADE", index=False)
    quantity: Mapped[int] = mapped_column(Integer)


class Shipment(IdMixin, TimestampMixin, Base):
    __tablename__ = "shipments"
    __table_args__ = (UniqueConstraint("supplier_order_id", "tracking_number"),)

    supplier_order_id: Mapped[int] = fk("supplier_orders.id", ondelete="CASCADE")
    carrier: Mapped[str] = mapped_column(String(80))
    tracking_number: Mapped[str] = mapped_column(String(120), index=True)
    tracking_url: Mapped[str | None] = mapped_column(String(500))
    status: Mapped[ShipmentStatus] = mapped_column(
        enum_type(ShipmentStatus, "shipment_status"), default=ShipmentStatus.LABEL_CREATED
    )
    shipped_at: Mapped[datetime | None] = mapped_column(DateTime)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime)
    # Set when a perfume travels with a carrier its transport review does not list.
    compliance_note: Mapped[str | None] = mapped_column(String(300))
    events: Mapped[list["TrackingEvent"]] = relationship(
        cascade="all, delete-orphan", order_by="TrackingEvent.occurred_at"
    )


class TrackingEvent(IdMixin, Base):
    __tablename__ = "tracking_events"
    __table_args__ = (UniqueConstraint("shipment_id", "status", "occurred_at"),)

    shipment_id: Mapped[int] = fk("shipments.id", ondelete="CASCADE")
    status: Mapped[ShipmentStatus] = mapped_column(
        enum_type(ShipmentStatus, "tracking_event_status")
    )
    description: Mapped[str] = mapped_column(String(500), default="")
    location: Mapped[str | None] = mapped_column(String(200))
    occurred_at: Mapped[datetime] = mapped_column(DateTime)


class ReturnRequest(IdMixin, TimestampMixin, Base):
    """A customer claim on one line; an administrator decides it."""

    __tablename__ = "return_requests"
    __table_args__ = (UniqueConstraint("order_item_id"),)

    order_item_id: Mapped[int] = fk("order_items.id", ondelete="CASCADE", index=False)
    reason: Mapped[ReturnReason] = mapped_column(enum_type(ReturnReason, "return_reason"))
    description: Mapped[str] = mapped_column(String(1000), default="")
    evidence_urls: Mapped[list[str]] = mapped_column(JSON, default=list)
    # Cosmetics only: declared condition of the item (hygiene seal).
    package_state: Mapped[PackageState | None] = mapped_column(
        enum_type(PackageState, "package_state"), nullable=True
    )
    status: Mapped[ReturnStatus] = mapped_column(
        enum_type(ReturnStatus, "return_status"), default=ReturnStatus.REQUESTED
    )
    # Null when the supplier's deadline for this reason is not known.
    within_deadline: Mapped[bool | None] = mapped_column()
    resolution: Mapped[ReturnResolution | None] = mapped_column(
        enum_type(ReturnResolution, "return_resolution"), nullable=True
    )
    reviewed_by_user_id: Mapped[int | None] = fk("users.id", ondelete="SET NULL", nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    # Exchange: the size or colour the customer wants instead, from the same product.
    exchange_variant_id: Mapped[int | None] = fk(
        "product_variants.id", ondelete="SET NULL", nullable=True, index=False
    )
    # The parcel coming back. A label only when the supplier or carrier gives one.
    return_carrier: Mapped[str] = mapped_column(String(100), default="")
    return_tracking_number: Mapped[str] = mapped_column(String(100), default="")
    return_label_url: Mapped[str] = mapped_column(String(500), default="")
    received_at: Mapped[datetime | None] = mapped_column(DateTime)


class CategoryReturnPolicy(IdMixin, TimestampMixin, Base):
    """The shop's own commercial terms for a category, inherited by its sub-categories.

    Not the customer's legal rights, and not the supplier's terms: those are shown apart.
    """

    __tablename__ = "category_return_policies"
    __table_args__ = (UniqueConstraint("category_id"),)

    category_id: Mapped[int] = fk("categories.id", ondelete="CASCADE", index=False)
    # Days after delivery to ask for a return for a reason that is not a fault (size, colour,
    # change of mind). Faults are always handled. Null: no return for those reasons.
    return_days: Mapped[int | None] = mapped_column(Integer)
    exchange_allowed: Mapped[bool] = mapped_column(default=True)
    # Swimwear, underwear, earrings...: returned only when faulty.
    final_sale: Mapped[bool] = mapped_column(default=False)
    conditions: Mapped[str] = mapped_column(String(500), default="")
    conditions_en: Mapped[str | None] = mapped_column(String(500))
