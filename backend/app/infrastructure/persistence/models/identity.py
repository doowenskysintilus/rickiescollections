"""Users, roles, permissions, customers, addresses and revoked tokens."""

from datetime import datetime

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Table
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infrastructure.persistence.base import Base
from app.infrastructure.persistence.columns import (
    BigIntId,
    IdMixin,
    SoftDeleteMixin,
    TimestampMixin,
    fk,
)

user_roles = Table(
    "user_roles",
    Base.metadata,
    Column("user_id", BigIntId, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("role_id", BigIntId, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
)

role_permissions = Table(
    "role_permissions",
    Base.metadata,
    Column("role_id", BigIntId, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True),
    Column(
        "permission_id",
        BigIntId,
        ForeignKey("permissions.id", ondelete="CASCADE"),
        primary_key=True,
    ),
)


class Permission(IdMixin, Base):
    __tablename__ = "permissions"

    code: Mapped[str] = mapped_column(String(100), unique=True)
    description: Mapped[str] = mapped_column(String(255), default="")


class Role(IdMixin, Base):
    __tablename__ = "roles"

    name: Mapped[str] = mapped_column(String(50), unique=True)
    permissions: Mapped[list[Permission]] = relationship(secondary=role_permissions)


class User(IdMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    # Incremented to invalidate every token issued before (password change).
    auth_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime)
    roles: Mapped[list[Role]] = relationship(secondary=user_roles)
    customer: Mapped["Customer | None"] = relationship(back_populates="user")


class Customer(IdMixin, TimestampMixin, Base):
    __tablename__ = "customers"

    user_id: Mapped[int] = mapped_column(
        BigIntId, ForeignKey("users.id", ondelete="RESTRICT"), unique=True
    )
    first_name: Mapped[str] = mapped_column(String(100))
    last_name: Mapped[str] = mapped_column(String(100))
    phone: Mapped[str | None] = mapped_column(String(40))
    preferred_currency: Mapped[str] = mapped_column(String(3), default="CAD")
    preferred_locale: Mapped[str] = mapped_column(String(5), default="en")
    user: Mapped[User] = relationship(back_populates="customer")
    addresses: Mapped[list["Address"]] = relationship(cascade="all, delete-orphan")


class Address(IdMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "addresses"

    customer_id: Mapped[int] = fk("customers.id", ondelete="CASCADE")
    recipient_name: Mapped[str] = mapped_column(String(200))
    line1: Mapped[str] = mapped_column(String(200))
    line2: Mapped[str | None] = mapped_column(String(200))
    city: Mapped[str] = mapped_column(String(100))
    region: Mapped[str] = mapped_column(String(50))
    postal_code: Mapped[str] = mapped_column(String(20))
    country_code: Mapped[str] = mapped_column(String(2))
    phone: Mapped[str | None] = mapped_column(String(40))


class RevokedToken(IdMixin, Base):
    """Refresh/access token deny-list (logout and refresh rotation)."""

    __tablename__ = "revoked_tokens"

    jti: Mapped[str] = mapped_column(String(36), unique=True)
    user_id: Mapped[int] = fk("users.id", ondelete="CASCADE")
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)
