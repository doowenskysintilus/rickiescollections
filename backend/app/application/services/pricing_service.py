"""Quotes and unprofitable-price alerts built on the pure pricing engine."""

from dataclasses import asdict, dataclass
from decimal import Decimal

from app.application.dto.catalog import ExchangeRateInput, PriceQuoteInput
from app.application.interfaces.unit_of_work import UnitOfWorkFactory
from app.application.services import audit
from app.application.services.currency_service import find_rate, require_rate
from app.application.services.price_view import current_price
from app.application.services.seller_service import commission_rate
from app.domain.exceptions.domain_error import DomainError
from app.domain.services.pricing import CostInputs, analyze, minimum_selling_price
from app.infrastructure.persistence.models.commerce import ExchangeRate


@dataclass(frozen=True, slots=True)
class FeeSchedule:
    """Payment processor fees (verify against the merchant's actual contract), and the
    share of the price the shop must keep once supplier, fees and seller are paid."""

    rate: Decimal
    fixed: Decimal
    min_margin: Decimal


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
        with self._uow() as uow:
            fx_rate = require_rate(uow, data.supplier_currency, data.selling_currency)
        inputs = CostInputs(
            supplier_cost=data.supplier_cost,
            supplier_shipping=data.supplier_shipping,
            fx_rate=fx_rate,
            fee_rate=self._fees.rate,
            fee_fixed=self._fees.fixed,
            tax_rate=data.tax_rate,
            discount_rate=data.discount_rate,
        )
        result: dict[str, object] = {
            "currency": data.selling_currency,
            "minimum_selling_price": str(minimum_selling_price(inputs, data.target_margin_rate)),
        }
        if data.list_price is not None:
            analysis = analyze(data.list_price, inputs)
            result["analysis"] = {k: str(v) for k, v in asdict(analysis).items()}
        return result

    def unprofitable_offers(self) -> list[dict[str, object]]:
        """Published variants that no longer leave the shop its minimum margin."""

        alerts: list[dict[str, object]] = []
        with self._uow() as uow:
            target = commission_rate(uow) + self._fees.min_margin
            for product in uow.catalog.all_published():
                for variant in product.variants:
                    for offer in uow.catalog.active_offers(variant.id):
                        fx_rate = find_rate(uow, offer.currency, variant.currency)
                        reason = "exchange_rate_missing"
                        if fx_rate is not None:
                            inputs = CostInputs(
                                supplier_cost=offer.cost,
                                supplier_shipping=offer.shipping_cost,
                                fx_rate=fx_rate,
                                fee_rate=self._fees.rate,
                                fee_fixed=self._fees.fixed,
                            )
                            try:
                                if current_price(variant) >= minimum_selling_price(inputs, target):
                                    continue
                            except DomainError:
                                pass  # fees, seller and margin take the whole price
                            reason = "unprofitable"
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
