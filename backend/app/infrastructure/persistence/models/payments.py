"""Customer payments and refunds. No card data is ever stored."""

from decimal import Decimal

from sqlalchemy import CheckConstraint, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.domain.value_objects.statuses import PaymentStatus, RefundStatus
from app.infrastructure.persistence.base import Base
from app.infrastructure.persistence.columns import (
    IdMixin,
    TimestampMixin,
    currency_check,
    enum_type,
    fk,
    money,
)


class Payment(IdMixin, TimestampMixin, Base):
    __tablename__ = "payments"
    __table_args__ = (
        UniqueConstraint("provider", "provider_payment_id"),
        currency_check(),
        CheckConstraint("amount > 0", name="amount_positive"),
    )

    order_id: Mapped[int] = fk("orders.id")
    provider: Mapped[str] = mapped_column(String(30))
    provider_payment_id: Mapped[str] = mapped_column(String(150))
    status: Mapped[PaymentStatus] = mapped_column(
        enum_type(PaymentStatus, "payment_status"), default=PaymentStatus.PENDING
    )
    amount: Mapped[Decimal] = money()
    currency: Mapped[str] = mapped_column(String(3))
    failure_code: Mapped[str | None] = mapped_column(String(100))
    refunds: Mapped[list["Refund"]] = relationship()


class Refund(IdMixin, TimestampMixin, Base):
    __tablename__ = "refunds"
    __table_args__ = (CheckConstraint("amount > 0", name="amount_positive"),)

    payment_id: Mapped[int] = fk("payments.id")
    idempotency_key: Mapped[str] = mapped_column(String(80), unique=True)
    provider_refund_id: Mapped[str | None] = mapped_column(String(150), unique=True)
    amount: Mapped[Decimal] = money()
    reason: Mapped[str] = mapped_column(String(255), default="")
    status: Mapped[RefundStatus] = mapped_column(
        enum_type(RefundStatus, "refund_status"), default=RefundStatus.PENDING
    )
    requested_by_user_id: Mapped[int | None] = fk("users.id", ondelete="SET NULL", nullable=True)
