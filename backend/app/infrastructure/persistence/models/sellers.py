"""Sellers who promote the house catalogue, their classes and their quarterly gifts."""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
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


class SellerProgramVersion(IdMixin, Base):
    """Append-only: the rules of the classes, in force from the first day of a quarter."""

    __tablename__ = "seller_programs"

    starts_on: Mapped[date] = mapped_column(Date)
    content: Mapped[dict[str, object]] = mapped_column(JSON)
    set_by_user_id: Mapped[int | None] = fk("users.id", ondelete="SET NULL", nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SellerClassChange(IdMixin, Base):
    """Append-only: the latest row is the seller's class. None: the first class."""

    __tablename__ = "seller_class_changes"

    seller_id: Mapped[int] = fk("sellers.id", ondelete="CASCADE")
    class_key: Mapped[int] = mapped_column(Integer)
    # As they were: the class may be renamed or deleted later.
    class_name: Mapped[str] = mapped_column(String(40))
    class_orders: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(10))  # RISE, DROP or MANUAL
    note: Mapped[str] = mapped_column(String(200), default="")
    # The quarter's figures that decided it.
    orders: Mapped[int] = mapped_column(Integer)
    revenue: Mapped[Decimal] = money()
    changed_on: Mapped[date] = mapped_column(Date)


class SellerReward(IdMixin, TimestampMixin, Base):
    """A quarter's gift, with the figures that earned it and what the seller chose."""

    __tablename__ = "seller_rewards"
    __table_args__ = (UniqueConstraint("seller_id", "period_start"),)

    # No index of its own: the unique constraint above starts with it.
    seller_id: Mapped[int] = fk("sellers.id", ondelete="CASCADE", index=False)
    period_start: Mapped[date] = mapped_column(Date)
    class_name: Mapped[str] = mapped_column(String(40))
    class_name_en: Mapped[str] = mapped_column(String(40))
    orders: Mapped[int] = mapped_column(Integer)
    items: Mapped[int] = mapped_column(Integer)
    revenue: Mapped[Decimal] = money()
    # Worth one or the other; the share turns what is left of the articles back into cash.
    cash: Mapped[Decimal] = money()
    articles: Mapped[Decimal] = money()
    article_share: Mapped[Decimal] = mapped_column(Numeric(5, 2))
    choose_by: Mapped[date] = mapped_column(Date)
    chosen_at: Mapped[datetime | None] = mapped_column(DateTime)
    cash_due: Mapped[Decimal | None] = money(nullable=True)  # with the commission
    picks: Mapped[list[dict[str, object]]] = mapped_column(JSON, default=list)
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime)
    seller: Mapped[Seller] = relationship()


class SellerPayout(IdMixin, Base):
    """Money sent to a seller outside the site, typed in by an administrator."""

    __tablename__ = "seller_payouts"

    # RESTRICT: accounting keeps what was paid.
    seller_id: Mapped[int] = fk("sellers.id")
    amount: Mapped[Decimal] = money()
    currency: Mapped[str] = mapped_column(String(3))
    paid_on: Mapped[date] = mapped_column(Date)
    reference: Mapped[str] = mapped_column(String(100), default="")
    recorded_by_user_id: Mapped[int | None] = fk("users.id", ondelete="SET NULL", nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
