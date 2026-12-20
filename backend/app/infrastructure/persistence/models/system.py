"""Notifications, inbound webhook events and audit logs."""

from datetime import date, datetime

from sqlalchemy import JSON, Date, DateTime, Index, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.domain.value_objects.statuses import WebhookStatus
from app.infrastructure.persistence.base import Base
from app.infrastructure.persistence.columns import (
    BigIntId,
    IdMixin,
    TimestampMixin,
    enum_type,
    fk,
    utcnow,
)


class Notification(IdMixin, TimestampMixin, Base):
    __tablename__ = "notifications"

    user_id: Mapped[int | None] = fk("users.id", ondelete="CASCADE", nullable=True)
    kind: Mapped[str] = mapped_column(String(60))
    payload: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    dedupe_key: Mapped[str] = mapped_column(String(150), unique=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime)
    read_at: Mapped[datetime | None] = mapped_column(DateTime)


class WebhookEvent(IdMixin, Base):
    """(provider, external_event_id) uniqueness makes redelivery harmless."""

    __tablename__ = "webhook_events"
    __table_args__ = (UniqueConstraint("provider", "external_event_id"),)

    provider: Mapped[str] = mapped_column(String(50))
    external_event_id: Mapped[str] = mapped_column(String(150))
    event_type: Mapped[str] = mapped_column(String(100))
    payload: Mapped[dict[str, object]] = mapped_column(JSON)
    status: Mapped[WebhookStatus] = mapped_column(
        enum_type(WebhookStatus, "webhook_status"), default=WebhookStatus.RECEIVED
    )
    error: Mapped[str | None] = mapped_column(String(500))
    received_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime)


class Visit(IdMixin, Base):
    """One visitor, one page, one day. `visitor` is a keyed hash that changes every day."""

    __tablename__ = "visits"
    __table_args__ = (UniqueConstraint("day", "visitor", "path"),)

    day: Mapped[date] = mapped_column(Date)
    visitor: Mapped[str] = mapped_column(String(32))
    path: Mapped[str] = mapped_column(String(200))
    referrer: Mapped[str] = mapped_column(String(100), default="")  # another site's host name
    language: Mapped[str] = mapped_column(String(2))
    views: Mapped[int] = mapped_column(Integer, default=1)


class StoreSetting(Base):
    """A shop setting changed in the dashboard; without a row, the environment value applies."""

    __tablename__ = "store_settings"

    key: Mapped[str] = mapped_column(String(60), primary_key=True)
    value: Mapped[object] = mapped_column(JSON)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class AuditLog(IdMixin, Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_entity", "entity_type", "entity_id"),)

    actor_user_id: Mapped[int | None] = fk("users.id", ondelete="SET NULL", nullable=True)
    action: Mapped[str] = mapped_column(String(100))
    entity_type: Mapped[str] = mapped_column(String(60))
    entity_id: Mapped[int | None] = mapped_column(BigIntId)
    details: Mapped[dict[str, object]] = mapped_column(JSON, default=dict)
    request_id: Mapped[str | None] = mapped_column(String(100))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
