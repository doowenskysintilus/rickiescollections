"""What the application may ask of a supplier, whoever that supplier is.

An adapter declares its capabilities. Anything it does not declare raises
UnsupportedOperation: nothing is emulated and nothing is guessed.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from app.domain.value_objects.statuses import ShipmentStatus


class Capability(StrEnum):
    AUTHENTICATE = "authenticate"
    PRODUCTS = "get_products"
    PRODUCT_DETAILS = "get_product_details"
    VARIANTS = "get_product_variants"
    INVENTORY = "get_inventory"
    PRICES = "get_prices"
    CREATE_ORDER = "create_order"
    ORDER_STATUS = "get_order_status"
    TRACKING = "get_tracking"
    FIND_ORDER = "find_order_by_reference"
    CANCEL_ORDER = "cancel_order"
    WEBHOOK = "handle_webhook"
    SHIPPING_RATES = "get_shipping_rates"


class SupplierError(Exception):
    """A supplier call failed. Messages never contain URLs or credentials."""


class UnsupportedOperation(SupplierError):
    pass


class MissingCredentials(SupplierError):
    pass


class SupplierRejected(SupplierError):
    """The supplier refused the request and recorded nothing: safe to try again."""


class SupplierUnavailable(SupplierError):
    """A read failed for a passing reason (rate limit, timeout, server error)."""


class OrderOutcomeUnknown(SupplierError):
    """An order may or may not exist. Reconcile before doing anything else."""


@dataclass(frozen=True, slots=True)
class CatalogItem:
    sku: str
    product_id: str
    title: str
    option_label: str
    cost: Decimal
    currency: str
    in_stock: bool
    material_claim: str = ""
    finish: str = ""
    description: str = ""
    image_urls: Sequence[str] = ()
    specifications: Mapping[str, str] = field(default_factory=dict)
    # Units the supplier reports; None when it only says in stock or not.
    stock_quantity: int | None = None


@dataclass(frozen=True, slots=True)
class ShippingQuote:
    country: str
    fee: Decimal
    currency: str
    parcels: int


@dataclass(frozen=True, slots=True)
class OrderLine:
    sku: str
    quantity: int


@dataclass(frozen=True, slots=True)
class OrderRequest:
    reference: str
    lines: Sequence[OrderLine]
    # Keys: name, phone, address1, address2, city, province, zip, country.
    ship_to: Mapping[str, str]


@dataclass(frozen=True, slots=True)
class PlacedOrder:
    external_id: str | None
    payment_url: str | None = None
    note: str | None = None


@dataclass(frozen=True, slots=True)
class Parcel:
    tracking_number: str
    carrier: str
    tracking_url: str | None
    status: ShipmentStatus
    shipped_at: datetime | None = None
    delivered_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class OrderState:
    external_id: str
    paid: bool
    cancelled: bool = False
    parcels: Sequence[Parcel] = ()
    fully_shipped: bool = False
    note: str | None = None  # shown to operators, e.g. why the supplier holds the order


class SupplierAdapter:
    """Base adapter: every operation is unsupported until a subclass provides it."""

    key = ""
    capabilities: frozenset[Capability] = frozenset()
    credential_names: tuple[str, ...] = ()
    unsupported_reason = "The supplier does not document this operation."
    # For an adapter without capabilities: what is still missing from the supplier.
    waiting_for = "WAITING_FOR_ACCESS"
    # Brands linked to the supplier, for a catalog too large to be read whole.
    brands: Sequence[str] = ()
    # SKUs already entered for this supplier, least recently read first, for a catalog read item
    # by item: {sku: (title, specifications, cost, currency)}.
    known: Mapping[str, tuple[str, Mapping[str, str], Decimal | None, str | None]] = {}
    # True when get_products returns only a batch: the SKUs it leaves out are not out of stock.
    partial = False

    def _unsupported(self, capability: Capability) -> UnsupportedOperation:
        return UnsupportedOperation(f"{self.key}: {capability} — {self.unsupported_reason}")

    def authenticate(self) -> None:
        """Prove the credentials with a real call; raise if they do not work."""

        raise self._unsupported(Capability.AUTHENTICATE)

    def get_products(self) -> list[CatalogItem]:
        raise self._unsupported(Capability.PRODUCTS)

    def get_product_details(self, sku: str) -> CatalogItem:
        if Capability.PRODUCT_DETAILS not in self.capabilities:
            raise self._unsupported(Capability.PRODUCT_DETAILS)
        for item in self.get_products():
            if item.sku == sku:
                return item
        raise SupplierRejected(f"Unknown supplier SKU {sku}.")

    def get_product_variants(self, product_id: str) -> list[CatalogItem]:
        if Capability.VARIANTS not in self.capabilities:
            raise self._unsupported(Capability.VARIANTS)
        return [item for item in self.get_products() if item.product_id == product_id]

    def get_inventory(self) -> dict[str, bool]:
        if Capability.INVENTORY not in self.capabilities:
            raise self._unsupported(Capability.INVENTORY)
        return {item.sku: item.in_stock for item in self.get_products()}

    def get_prices(self) -> dict[str, tuple[Decimal, str]]:
        if Capability.PRICES not in self.capabilities:
            raise self._unsupported(Capability.PRICES)
        return {item.sku: (item.cost, item.currency) for item in self.get_products()}

    def create_order(self, order: OrderRequest) -> PlacedOrder:
        raise self._unsupported(Capability.CREATE_ORDER)

    def find_order(self, reference: str) -> tuple[str | None, bool]:
        """(external id or None, whether the search covered every order)."""

        raise self._unsupported(Capability.FIND_ORDER)

    def get_order_status(self, external_id: str) -> OrderState:
        raise self._unsupported(Capability.ORDER_STATUS)

    def get_tracking(self, external_id: str) -> Sequence[Parcel]:
        if Capability.TRACKING not in self.capabilities:
            raise self._unsupported(Capability.TRACKING)
        return self.get_order_status(external_id).parcels

    def cancel_order(self, external_id: str) -> None:
        raise self._unsupported(Capability.CANCEL_ORDER)

    def handle_webhook(self, headers: Mapping[str, str], payload: bytes) -> None:
        raise self._unsupported(Capability.WEBHOOK)

    def shipping_destinations(self) -> set[str]:
        """ISO country codes the supplier says it ships to."""

        raise self._unsupported(Capability.SHIPPING_RATES)

    def quote_shipping(self, country: str, quantity: int) -> ShippingQuote:
        raise self._unsupported(Capability.SHIPPING_RATES)
