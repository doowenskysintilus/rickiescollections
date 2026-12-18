"""Reusable column types and mixins shared by every model."""

from datetime import UTC, datetime
from decimal import Decimal
from enum import StrEnum
from typing import Any

from sqlalchemy import BigInteger, CheckConstraint, DateTime, Enum, ForeignKey, Integer, Numeric
from sqlalchemy.orm import Mapped, mapped_column

# SQLite (unit tests) only auto-increments INTEGER primary keys.
BigIntId = BigInteger().with_variant(Integer, "sqlite")

# Monetary values are DECIMAL; floats are never used for money.
MoneyAmount = Numeric(12, 2)


def utcnow() -> datetime:
    """Naive UTC, matching MySQL DATETIME with a +00:00 session time zone."""

    return datetime.now(UTC).replace(tzinfo=None)


def enum_type(enum_class: type[StrEnum], name: str) -> Enum:
    """VARCHAR + CHECK so that adding a state does not require ALTER ... ENUM."""

    return Enum(
        enum_class,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=32,
        values_callable=lambda members: [member.value for member in members],
    )


def currency_check(
    column: str = "currency", allowed: tuple[str, ...] = ("CAD", "USD")
) -> CheckConstraint:
    listed = ", ".join(f"'{code}'" for code in allowed)
    return CheckConstraint(f"{column} IN ({listed})", name=f"{column}_supported")


# Suppliers may bill in EUR; customers still pay in CAD or USD.
SUPPLIER_CURRENCIES = ("CAD", "USD", "EUR")


def fk(
    target: str, *, ondelete: str = "RESTRICT", nullable: bool = False, index: bool = True
) -> Mapped[Any]:
    return mapped_column(
        BigIntId, ForeignKey(target, ondelete=ondelete), nullable=nullable, index=index
    )


def money(*, nullable: bool = False, default: Decimal | None = None) -> Mapped[Any]:
    return mapped_column(MoneyAmount, nullable=nullable, default=default)


class IdMixin:
    id: Mapped[int] = mapped_column(BigIntId, primary_key=True, autoincrement=True)


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )


class SoftDeleteMixin:
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
