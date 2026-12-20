"""Quotes, target margins, suggested prices and alerts built on the pure pricing engine."""

from collections.abc import Callable
from dataclasses import asdict
from decimal import Decimal

from app.application.dto.catalog import ExchangeRateInput, PriceQuoteInput, PricesInput
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.currency_service import find_rate, require_rate
from app.application.services.price_view import (
    current_price,
    fixed_prices,
    landed_cost,
    reprice,
)
from app.application.services.seller_program import highest_commission
from app.core.exceptions.errors import NotFoundError
from app.domain.exceptions.domain_error import DomainError
from app.domain.services.pricing import CENT, CostInputs, analyze, minimum_selling_price
from app.infrastructure.persistence.models.catalog import Category, Product, ProductVariant
from app.infrastructure.persistence.models.commerce import ExchangeRate
from app.infrastructure.persistence.models.suppliers import SupplierOffer

ZERO = Decimal("0")
DEFAULT_MARGIN = Decimal("0.30")  # until a category says otherwise


class FeeSchedule:
    """Payment processor fees (verify against the merchant's actual contract), and the
    share of the price the shop must keep once supplier, fees and seller are paid."""

    def __init__(self, rate: Decimal, fixed: Decimal, min_margin: Decimal) -> None:
        self._read: Callable[[], tuple[Decimal, Decimal, Decimal]] = lambda: (
            rate,
            fixed,
            min_margin,
        )

    @classmethod
    def live(cls, read: Callable[[], tuple[Decimal, Decimal, Decimal]]) -> "FeeSchedule":
        """Read again on each use: the values can change in the dashboard."""

        fees = cls(ZERO, ZERO, ZERO)
        fees._read = read
        return fees

    @property
    def rate(self) -> Decimal:
        return self._read()[0]

    @property
    def fixed(self) -> Decimal:
        return self._read()[1]

    @property
    def min_margin(self) -> Decimal:
        return self._read()[2]


def category_margin(uow: UnitOfWork, category_id: int | None) -> Decimal:
    """The category's own target, or the closest one above it, as a share of the price."""

    for _ in range(20):
        category = uow.get(Category, category_id) if category_id else None
        if category is None:
            break
        if category.target_margin_percent is not None:
            return category.target_margin_percent / 100
        category_id = category.parent_id
    return DEFAULT_MARGIN


def wanted_margin(uow: UnitOfWork, category_id: int, fees: FeeSchedule) -> Decimal:
    """The target, raised if needed so that a sale through a seller keeps the minimum margin."""

    return max(category_margin(uow, category_id), highest_commission(uow) + fees.min_margin)


class PricingService:
    def __init__(self, uow_factory: UnitOfWorkFactory, fees: FeeSchedule) -> None:
        self._uow = uow_factory
        self._fees = fees

    def record_rate(self, data: ExchangeRateInput, actor_id: int) -> int:
        with self._uow() as uow:
            rate = ExchangeRate(**data.model_dump())
            uow.add(rate)
            uow.flush()
            audit.record(uow, actor_id, "exchange_rate.recorded", "exchange_rate", rate.id)
            return rate.id

    def quote(self, data: PriceQuoteInput) -> dict[str, object]:
        """The analysis is made at the typed price, or at the recommended one without it."""

        with self._uow() as uow:
            fx_rate = require_rate(uow, data.supplier_currency, data.selling_currency)
            commission = highest_commission(uow) if data.with_commission else ZERO
            target = data.target_margin_rate
            if target is None:
                target = category_margin(uow, data.category_id)
        inputs = CostInputs(
            supplier_cost=data.supplier_cost,
            supplier_shipping=data.supplier_shipping,
            fx_rate=fx_rate,
            fee_rate=self._fees.rate,
            fee_fixed=self._fees.fixed,
            tax_rate=data.tax_rate,
            discount_rate=data.discount_rate,
            commission_rate=commission,
            extra_costs=data.personalization + data.packaging,
            operating_costs=data.operating_costs,
            duty_rate=data.duty_rate,
            import_fees=data.import_fees,
            advertising=data.advertising,
        )
        recommended = minimum_selling_price(inputs, target)
        customs = inputs.landed_cost - (data.supplier_cost + data.supplier_shipping) * fx_rate
        price = recommended if data.list_price is None else data.list_price
        return {
            "currency": data.selling_currency,
            "fx_rate": f"{fx_rate.normalize():f}",
            "target_margin_percent": f"{(target * 100).normalize():f}",
            "break_even_price": str(minimum_selling_price(inputs, ZERO)),
            "minimum_selling_price": str(recommended),
            "analyzed_price": str(price),
            "extra_costs": str(inputs.extra_costs),
            "operating_costs": str(inputs.operating_costs),
            "advertising": str(inputs.advertising),
            "customs": str(customs.quantize(CENT)),
            "analysis": {k: str(v) for k, v in asdict(analyze(price, inputs)).items()},
        }

    # -- target margins ------------------------------------------------------------

    def category_margins(self) -> list[dict[str, object]]:
        with self._uow() as uow:
            return [
                {
                    "id": c.id,
                    "name": c.name,
                    "parent_id": c.parent_id,
                    "percent": None
                    if c.target_margin_percent is None
                    else f"{c.target_margin_percent.normalize():f}",
                    "applied_percent": f"{(category_margin(uow, c.id) * 100).normalize():f}",
                }
                for c in uow.list_all(Category)
            ]

    def set_category_margin(self, category_id: int, percent: Decimal | None, actor_id: int) -> None:
        with self._uow() as uow:
            category = uow.get(Category, category_id)
            if category is None:
                raise NotFoundError("Category", str(category_id))
            category.target_margin_percent = percent
            audit.record(
                uow,
                actor_id,
                "category.margin_set",
                "category",
                category_id,
                percent=None if percent is None else str(percent),
            )

    # -- suggested prices ------------------------------------------------------------

    def suggestions(self) -> list[dict[str, object]]:
        """Every article with the price that reaches its target, dearest supplier counted.

        Nothing changes by itself: apply_prices is the team's decision.
        """

        with self._uow() as uow:
            floor = highest_commission(uow) + self._fees.min_margin
            items: list[dict[str, object]] = []
            for product in uow.list_all(Product):
                if product.deleted_at is not None:
                    continue
                target = wanted_margin(uow, product.category_id, self._fees)
                for variant in product.variants:
                    if variant.deleted_at is not None or not variant.is_active:
                        continue
                    cost = landed_cost(uow, variant.id, variant.currency)
                    recommended = None if cost is None else self._price_for(cost, target)
                    reason = None
                    if cost is None:
                        known = bool(uow.catalog.active_offers(variant.id))
                        reason = "exchange_rate_missing" if known else "no_supplier"
                    items.append(
                        {
                            "variant_id": variant.id,
                            "product_id": product.id,
                            "category_id": product.category_id,
                            "title": product.title,
                            "name": variant.name,
                            "currency": variant.currency,
                            "price": str(variant.price),
                            "current_price": str(current_price(variant)),
                            "other_price": None
                            if variant.other_price is None
                            else str(variant.other_price),
                            "cost": None if cost is None else f"{cost:.2f}",
                            "target_percent": f"{(target * 100).normalize():f}",
                            "recommended": None if recommended is None else str(recommended),
                            "below_minimum": self._below(uow, variant, floor),
                            "reason": reason,
                        }
                    )
            return items

    def apply_prices(self, data: PricesInput, actor_id: int) -> int:
        """All or nothing. A running sale keeps its percentage, as when one price is edited."""

        with self._uow() as uow:
            for row in data.prices:
                variant = uow.get(ProductVariant, row.variant_id)
                if not variant or variant.deleted_at is not None:
                    raise NotFoundError("Variant", str(row.variant_id))
                before = variant.price
                reprice(variant, row.price)
                audit.record(
                    uow,
                    actor_id,
                    "variant.repriced",
                    "variant",
                    variant.id,
                    before=str(before),
                    price=str(row.price),
                )
            return len(data.prices)

    def _price_for(self, landed: Decimal, margin: Decimal) -> Decimal | None:
        inputs = CostInputs(landed, ZERO, Decimal(1), self._fees.rate, self._fees.fixed)
        try:
            return minimum_selling_price(inputs, margin)
        except DomainError:
            return None  # fees, seller and margin take the whole price

    def _below(self, uow: UnitOfWork, variant: ProductVariant, floor: Decimal) -> bool:
        """In one of the currencies with a typed price, the shop keeps less than its minimum."""

        for currency, price in fixed_prices(variant).items():
            cost = landed_cost(uow, variant.id, currency)
            if cost is not None:
                lowest = self._price_for(cost, floor)
                if lowest is None or price.current < lowest:
                    return True
        return False

    def unprofitable_offers(self) -> list[dict[str, object]]:
        """Published variants that no longer leave the shop its minimum margin."""

        alerts: list[dict[str, object]] = []
        with self._uow() as uow:
            target = highest_commission(uow) + self._fees.min_margin
            for product in uow.catalog.all_published():
                for variant in product.variants:
                    for offer in uow.catalog.active_offers(variant.id):
                        if reason := self._loss(uow, variant, offer, target):
                            alerts.append(
                                {
                                    "product_id": product.id,
                                    "variant_id": variant.id,
                                    "offer_id": offer.id,
                                    "sku": variant.sku,
                                    "reason": reason,
                                }
                            )
        return alerts

    def _loss(
        self, uow: UnitOfWork, variant: ProductVariant, offer: SupplierOffer, target: Decimal
    ) -> str | None:
        missing = False
        for currency, price in fixed_prices(variant).items():
            rate = find_rate(uow, offer.currency, currency)
            if rate is None:
                missing = True
                continue
            lowest = self._price_for((offer.cost + offer.shipping_cost) * rate, target)
            if lowest is None or price.current < lowest:
                return "unprofitable"
        return "exchange_rate_missing" if missing else None
