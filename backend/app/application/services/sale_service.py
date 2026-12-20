"""Putting articles on sale by a percentage, one at a time or a whole group at once.

No discount may leave the shop less than its minimum margin, after supplier cost and shipping,
payment fees and a seller's commission. The commission is counted on every sale, as any order
can come through a seller's link.
"""

from decimal import Decimal

from app.application.dto.commerce import GroupClearInput, GroupSaleInput, SaleInput
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.price_view import fixed_prices, landed_cost, on_sale
from app.application.services.pricing_service import FeeSchedule
from app.application.services.seller_program import highest_commission
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.services.sale import CENT, discounted, max_discount, percent_off
from app.infrastructure.persistence.models.catalog import Category, Product, ProductVariant


class SaleService:
    def __init__(self, uow_factory: UnitOfWorkFactory, fees: FeeSchedule) -> None:
        self._uow = uow_factory
        self._fees = fees

    def list_articles(self) -> dict[str, object]:
        """Each article with what the sale form needs to work out its margin as one types."""

        with self._uow() as uow:
            commission = highest_commission(uow)
            chains = _ancestors(uow)
            products = sorted(
                (p for p in uow.list_all(Product) if p.deleted_at is None), key=lambda p: p.title
            )
            items = []
            for product in products:
                for v in product.variants:
                    if v.deleted_at is not None:
                        continue
                    cost, limit = self._limits(uow, v, commission)
                    items.append(
                        {
                            "variant_id": v.id,
                            "product_title": product.title,
                            "status": product.status.value,
                            "name": v.name,
                            "sku": v.sku,
                            "price": str(v.price),
                            "currency": v.currency,
                            "sale_price": None if v.sale_price is None else str(v.sale_price),
                            "percent": None
                            if v.sale_price is None
                            else str(percent_off(v.price, v.sale_price)),
                            "sale_starts_at": v.sale_starts_at.isoformat()
                            if v.sale_starts_at
                            else None,
                            "sale_ends_at": v.sale_ends_at.isoformat() if v.sale_ends_at else None,
                            "on_sale": on_sale(v),
                            # Supplier cost with shipping, in the article's currency; None: unknown.
                            "cost": None if cost is None else str(cost),
                            "max_percent": None if limit is None else str(limit),
                            "category_ids": chains.get(product.category_id, [product.category_id]),
                            "brand_id": product.brand_id,
                            "product_type": product.product_type.value,
                        }
                    )
            return {
                "items": items,
                "fee_rate": str(self._fees.rate),
                "fee_fixed": str(self._fees.fixed),
                "commission_percent": f"{commission * 100:.2f}",
                "min_margin_percent": str(self._fees.min_margin * 100),
            }

    def set_sale(self, variant_id: int, data: SaleInput, actor_id: int) -> None:
        with self._uow() as uow:
            variant = self._variant(uow, variant_id)
            _, limit = self._limits(uow, variant, highest_commission(uow))
            if limit is not None and data.percent > limit:
                raise ApplicationError(
                    "sale_below_margin",
                    "This discount leaves less than the minimum margin: "
                    f"at most {limit} % for this article.",
                    status_code=422,
                )
            if not _apply(variant, data):
                raise ApplicationError(
                    "invalid_sale_price",
                    "This discount does not give a sale price below the regular price.",
                    status_code=422,
                )
            audit.record(
                uow, actor_id, "sale.set", "product_variant", variant_id, percent=str(data.percent)
            )

    def clear_sale(self, variant_id: int, actor_id: int) -> None:
        with self._uow() as uow:
            _clear(self._variant(uow, variant_id))
            audit.record(uow, actor_id, "sale.cleared", "product_variant", variant_id)

    def set_group_sale(self, data: GroupSaleInput, actor_id: int) -> dict[str, int]:
        """All or nothing: refused when one article of the group would fall below the margin.

        Articles added to the group later are not included: apply again to cover them.
        """

        with self._uow() as uow:
            variants = _group(uow, data.target)
            commission = highest_commission(uow)
            limits = [self._limits(uow, v, commission)[1] for v in variants]
            known = [limit for limit in limits if limit is not None]
            losing = sum(1 for limit in known if data.percent > limit)
            if losing:
                raise ApplicationError(
                    "sale_below_margin",
                    f"{losing} article(s) would fall below the minimum margin: "
                    f"at most {min(known)} % for this group.",
                    status_code=422,
                )
            applied = sum(_apply(v, data) for v in variants)
            audit.record(
                uow,
                actor_id,
                "sale.group_set",
                "product_variant",
                None,
                target=data.target,
                percent=str(data.percent),
                applied=applied,
            )
            # A cent-priced article cannot take a discount: it is left at its price.
            return {"applied": applied, "skipped": len(variants) - applied}

    def clear_group_sale(self, data: GroupClearInput, actor_id: int) -> dict[str, int]:
        with self._uow() as uow:
            variants = [v for v in _group(uow, data.target) if v.sale_price is not None]
            for variant in variants:
                _clear(variant)
            audit.record(
                uow, actor_id, "sale.group_cleared", "product_variant", None, target=data.target
            )
            return {"cleared": len(variants)}

    def _limits(
        self, uow: UnitOfWork, variant: ProductVariant, commission: Decimal
    ) -> tuple[Decimal | None, Decimal | None]:
        """The dearest supplier's landed cost, and the largest safe discount. None: unknown.

        A price fixed in the other currency must hold too: the lowest limit applies.
        """

        own = landed_cost(uow, variant.id, variant.currency)
        if own is None:
            return None, None
        limits = []
        for currency, price in fixed_prices(variant).items():
            landed = landed_cost(uow, variant.id, currency)
            if landed is not None:
                limits.append(
                    max_discount(
                        price.regular,
                        landed,
                        self._fees.rate,
                        self._fees.fixed,
                        commission,
                        self._fees.min_margin,
                    )
                )
        return own.quantize(CENT), min(limits)

    @staticmethod
    def _variant(uow: UnitOfWork, variant_id: int) -> ProductVariant:
        variant = uow.get(ProductVariant, variant_id)
        if not variant or variant.deleted_at is not None:
            raise NotFoundError("Variant", str(variant_id))
        return variant


def _apply(variant: ProductVariant, data: SaleInput) -> bool:
    sale = discounted(variant.price, data.percent)
    if sale is None:
        return False
    variant.sale_price, variant.sale_starts_at, variant.sale_ends_at = (
        sale,
        data.starts_at,
        data.ends_at,
    )
    return True


def _clear(variant: ProductVariant) -> None:
    variant.sale_price = variant.sale_starts_at = variant.sale_ends_at = None


def _group(uow: UnitOfWork, target: str) -> list[ProductVariant]:
    kind, _, value = target.partition(":")
    products = [p for p in uow.list_all(Product) if p.deleted_at is None]
    if kind == "category":
        if uow.get(Category, int(value)) is None:
            raise NotFoundError("Category", value)
        inside = _with_descendants(uow, int(value))
        products = [p for p in products if p.category_id in inside]
    elif kind == "brand":
        if uow.brands.get(int(value)) is None:
            raise NotFoundError("Brand", value)
        products = [p for p in products if p.brand_id == int(value)]
    elif kind == "type":
        products = [p for p in products if p.product_type.value == value]
    return [v for p in products for v in p.variants if v.deleted_at is None]


def _ancestors(uow: UnitOfWork) -> dict[int, list[int]]:
    """Each category with every category above it: the page tells the group of an article."""

    parents = {c.id: c.parent_id for c in uow.list_all(Category)}
    chains: dict[int, list[int]] = {}
    for category in parents:
        chain: list[int] = []
        current: int | None = category
        while current is not None and current not in chain and len(chain) < 20:
            chain.append(current)
            current = parents.get(current)
        chains[category] = chain
    return chains


def _with_descendants(uow: UnitOfWork, category_id: int) -> set[int]:
    """A family takes in all its categories, however deep."""

    children: dict[int | None, list[int]] = {}
    for category in uow.list_all(Category):
        children.setdefault(category.parent_id, []).append(category.id)
    found, todo = set(), [category_id]
    while todo:
        current = todo.pop()
        if current not in found:
            found.add(current)
            todo.extend(children.get(current, []))
    return found
