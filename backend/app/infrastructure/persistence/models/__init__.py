"""Importing this package registers every table on Base.metadata."""

from app.infrastructure.persistence.models import (
    bundles,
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
    "bundles",
    "catalog",
    "commerce",
    "fulfillment",
    "identity",
    "payments",
    "sellers",
    "suppliers",
    "system",
]
