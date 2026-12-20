"""Sellers who promote the house catalogue, and the commission they all share."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.persistence.base import Base
from app.infrastructure.persistence.columns import (
    BigIntId,
    IdMixin,
    TimestampMixin,
    fk,
    money,
    utcnow,
)
from app.infrastructure.persistence.models.identity import User


class Seller(IdMixin, TimestampMixin, Base):
    __tablename__ = "sellers"

    user_id: Mapped[int] = mapped_column(
        BigIntId, ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    # The sub-domain of the seller's personal link; never changes once shared.
    slug: Mapped[str] = mapped_column(String(40), unique=True)
    display_name: Mapped[str] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    user: Mapped[User] = relationship()


class CommissionRate(IdMixin, Base):
    """Append-only history: the latest row applies, older ones explain past sales."""

    __tablename__ = "commission_rates"
    __table_args__ = (CheckConstraint("percent >= 0 AND percent <= 100", name="percent_range"),)

    percent: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    set_by_user_id: Mapped[int | None] = fk("users.id", ondelete="SET NULL", nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SellerReward(IdMixin, TimestampMixin, Base):
    """A gift for one of the best sellers of a quarter, with the figures that earned it."""

    __tablename__ = "seller_rewards"
    __table_args__ = (UniqueConstraint("seller_id", "period_start"),)

    # No index of its own: the unique constraint above starts with it.
    seller_id: Mapped[int] = fk("sellers.id", ondelete="CASCADE", index=False)
    period_start: Mapped[date] = mapped_column(Date)
    basis: Mapped[str] = mapped_column(String(10))  # SALES or REVENUE
    place: Mapped[int] = mapped_column(Integer)
    orders: Mapped[int] = mapped_column(Integer)
    revenue: Mapped[Decimal] = money()
    product_id: Mapped[int | None] = fk("products.id", ondelete="SET NULL", nullable=True)
    # Kept as they were: the product may be renamed or removed later.
    gift: Mapped[str] = mapped_column(String(200))
    gift_en: Mapped[str] = mapped_column(String(200))
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime)
    seller: Mapped[Seller] = relationship()
