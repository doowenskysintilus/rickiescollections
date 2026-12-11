"""Importing this package registers every table on Base.metadata."""

from app.infrastructure.persistence.models import (
    catalog,
    commerce,
    fulfillment,
    identity,
    payments,
    sellers,
    suppliers,
    system,
)

__all__ = [
    "catalog",
    "commerce",
    "fulfillment",
    "identity",
    "payments",
    "sellers",
    "suppliers",
    "system",
]
