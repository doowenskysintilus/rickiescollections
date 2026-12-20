"""Sales figures for the dashboard: totals, a time series and one table per dimension."""

from collections import defaultdict
from collections.abc import Callable, Collection, Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services.currency_service import convert, find_rate
from app.application.services.media_service import supplier_of
from app.application.services.pricing_service import FeeSchedule
from app.application.services.seller_program import CURRENCY, reward_cost
from app.application.services.seller_service import EARNED
from app.core.exceptions.errors import NotFoundError
from app.domain.value_objects.statuses import (
    FASHION_TYPES,
    OrderStatus,
    ProductType,
    SupplierOrderStatus,
)
from app.infrastructure.persistence.models.catalog import Category, ProductVariant
from app.infrastructure.persistence.models.commerce import Order, OrderItem
from app.infrastructure.persistence.models.identity import Customer
from app.infrastructure.persistence.models.sellers import Seller, SellerReward
from app.infrastructure.persistence.models.suppliers import Supplier, SupplierOffer

ZERO = Decimal("0.00")
TABLE_ROWS = 50  # rows per dashboard table; the page shows 5, then up to this
UNAVAILABLE_SHOWN = 100  # the count stays exact; the list is for acting on, not for exporting
DIMENSIONS = ("products", "categories", "families", "types", "brands", "suppliers", "countries")
OPEN = (
    SupplierOrderStatus.PENDING,
    SupplierOrderStatus.SUBMITTING,
    SupplierOrderStatus.SUBMITTED,
    SupplierOrderStatus.CONFIRMED,
)
FAILED = (SupplierOrderStatus.FAILED, SupplierOrderStatus.UNKNOWN, SupplierOrderStatus.CANCELLED)


class _Party:
    """A customer or a seller: orders paid and money brought in."""

    __slots__ = ("label", "email", "orders", "revenue", "commission", "gifts", "last_order")

    def __init__(self, label: str, email: str) -> None:
        self.label, self.email = label, email
        self.orders = 0
        self.revenue = self.commission = self.gifts = ZERO
        self.last_order = ""

    def view(self) -> dict[str, object]:
        return {
            "label": self.label,
            "email": self.email,
            "orders": self.orders,
            "revenue": f"{self.revenue:.2f}",
            "commission": f"{self.commission:.2f}",
            "gifts": f"{self.gifts:.2f}",
            "last_order": self.last_order,
        }


class _Row:
    __slots__ = ("label", "orders", "quantity", "revenue", "cost", "commission")

    def __init__(self, label: str) -> None:
        self.label = label
        self.orders: set[int] = set()
        self.quantity = 0
        self.revenue = ZERO
        self.cost = ZERO
        self.commission = ZERO

    def view(self) -> dict[str, object]:
        return {
            "label": self.label,
            "orders": len(self.orders),
            "quantity": self.quantity,
            "revenue": f"{self.revenue:.2f}",
            "cost": f"{self.cost:.2f}",
            "margin": f"{self.revenue - self.cost:.2f}",
        }


class StatsService:
    def __init__(self, uow_factory: UnitOfWorkFactory, fees: FeeSchedule) -> None:
        self._uow = uow_factory
        self._fees = fees

    def report(self, start: date, end: date, currency: str) -> dict[str, object]:
        """Paid orders whose payment falls between start and end, both days included."""

        with self._uow() as uow:
            money = Converter(uow, currency)
            current = uow.stats.paid_orders(start, end, EARNED)
            length = end - start + timedelta(days=1)
            previous = uow.stats.paid_orders(start - length, start - timedelta(1), EARNED)
            report = {
                "start": start.isoformat(),
                "end": end.isoformat(),
                "currency": currency,
                "summary": _summary(uow, money, self._fees, current, start, end),
                "previous": _summary(
                    uow, money, self._fees, previous, start - length, start - timedelta(1)
                ),
                "series": _series(money, current, start, end),
                **_tables(uow, money, current, gifts=_gifts(uow, start, end)),
            }
            # Currencies without a recorded rate were added unconverted: the page says so.
            return report | {"missing_rates": sorted(money.missing)}

    def seller_report(
        self, user_id: int, start: date, end: date, currency: str
    ) -> dict[str, object]:
        """A seller's own paid sales: no supplier cost, margin or customer detail."""

        with self._uow() as uow:
            seller = uow.sellers.by_user(user_id)
            if seller is None:
                raise NotFoundError("Seller", str(user_id))
            money = Converter(uow, currency)
            orders = [
                o for o in uow.find(Order, seller_id=seller.id) if o.status in EARNED and o.paid_at
            ]
            current = [o for o in orders if _within(o, start, end)]
            length = end - start + timedelta(days=1)
            previous = [o for o in orders if _within(o, start - length, start - timedelta(1))]
            recent = sorted(current, key=lambda o: o.paid_at or datetime.min, reverse=True)[:10]
            report: dict[str, object] = {
                "start": start.isoformat(),
                "end": end.isoformat(),
                "currency": currency,
                "summary": _seller_summary(money, current),
                "previous": _seller_summary(money, previous),
                "lifetime": _seller_summary(money, orders),
                "series": _series(money, current, start, end, lambda o: o.commission_amount),
                "products": _seller_products(uow, money, current),
                "recent": [
                    {
                        "paid_at": o.paid_at.isoformat() if o.paid_at else "",
                        "status": o.status.value,
                        "items": sum(item.quantity for item in o.items),
                        "sales": f"{money(o.subtotal, o.currency):.2f}",
                        "commission": f"{money(o.commission_amount, o.currency):.2f}",
                    }
                    for o in recent
                ],
            }
            return report | {"missing_rates": sorted(money.missing)}

    def fragrance_report(self, start: date, end: date, currency: str) -> dict[str, object]:
        """The perfume dashboard: stock and order counts now, sales over the period."""

        with self._uow() as uow:
            money = Converter(uow, currency)
            current = uow.stats.paid_orders(start, end, EARNED)
            tables = _tables(uow, money, current, keep=_is_perfume)
            counts, _ = _counts(uow, {ProductType.FRAGRANCE}, limit=0)
            counts["active_perfumes"] = counts.pop("active_products")
            del counts["unavailable_variants"]
            report: dict[str, object] = {
                "start": start.isoformat(),
                "end": end.isoformat(),
                "currency": currency,
                "counts": counts,
                **{name: tables[name] for name in ("products", "brands", "countries")},
                "suppliers": _supplier_performance(uow, current, tables["suppliers"]),
            }
            return report | {"missing_rates": sorted(money.missing)}

    def fashion_report(self, start: date, end: date, currency: str) -> dict[str, object]:
        """Clothes, shoes, bags, accessories: stock and orders now, sales over the period."""

        with self._uow() as uow:
            money = Converter(uow, currency)
            current = uow.stats.paid_orders(start, end, EARNED)
            tables = _tables(uow, money, current, keep=_is_fashion)
            counts, unavailable = _counts(uow, FASHION_TYPES, limit=UNAVAILABLE_SHOWN)
            counts["open_returns"], reasons = uow.stats.department_returns(
                FASHION_TYPES, start, end
            )
            products = tables["products"]
            assert isinstance(products, list)
            revenue = sum((Decimal(str(line["revenue"])) for line in products), ZERO)
            cost = sum((Decimal(str(line["cost"])) for line in products), ZERO)
            report: dict[str, object] = {
                "start": start.isoformat(),
                "end": end.isoformat(),
                "currency": currency,
                "counts": counts,
                # Articles only: shipping charged to the customer, fees and refunds are left out.
                "sales": {
                    "revenue": f"{revenue:.2f}",
                    "cost": f"{cost:.2f}",
                    "margin": f"{revenue - cost:.2f}",
                    "items_sold": sum(int(str(line["quantity"])) for line in products),
                    "orders": sum(_has_items(uow, o, _is_fashion) for o in current),
                },
                # Totals above are over every line; each table keeps its best rows only.
                **{
                    name: _top(tables[name])
                    for name in ("products", "brands", "categories", "countries")
                },
                "suppliers": _top(
                    _supplier_performance(uow, current, tables["suppliers"], _is_fashion)
                ),
                "unavailable": unavailable,
                "return_reasons": reasons,
            }
            return report | {"missing_rates": sorted(money.missing)}


class Converter:
    """Into the report currency. Without a recorded rate the amount is left as it is."""

    def __init__(self, uow: UnitOfWork, currency: str) -> None:
        self._uow = uow
        self._currency = currency
        self._rates: dict[str, Decimal | None] = {}
        self.missing: set[str] = set()

    def __call__(self, amount: Decimal | None, currency: str) -> Decimal:
        if not amount:
            return ZERO
        if currency == self._currency:
            return amount
        if currency not in self._rates:
            self._rates[currency] = find_rate(self._uow, currency, self._currency)
        rate = self._rates[currency]
        if rate is None:
            self.missing.add(currency)
            return amount
        return convert(amount, rate)

    def cost(self, order: Order, amount: Decimal, currency: str) -> Decimal:
        """A supplier cost, at the rate kept with the order: a later one does not change it."""

        frozen = (order.exchange_rates or {}).get(currency)
        if frozen is None or currency == self._currency:
            return self(amount, currency)
        return self(convert(amount, Decimal(frozen)), order.currency)


def _shipping(uow: UnitOfWork, money: Converter, order: Order, item: OrderItem) -> Decimal:
    """What the supplier asked to ship the line. Older orders did not keep it: today's price."""

    if item.unit_shipping is not None:
        return money.cost(order, item.unit_shipping * item.quantity, item.cost_currency)
    offer = uow.get(SupplierOffer, item.offer_id)
    return money(offer.shipping_cost * item.quantity, offer.currency) if offer else ZERO


def _within(order: Order, start: date, end: date) -> bool:
    assert order.paid_at is not None  # filtered by the caller
    return start <= order.paid_at.date() <= end


@dataclass(slots=True)
class _Spent:
    cost: Decimal = ZERO
    shipping: Decimal = ZERO
    packaging: Decimal = ZERO
    fees: Decimal = ZERO
    commissions: Decimal = ZERO

    @property
    def total(self) -> Decimal:
        return self.cost + self.shipping + self.packaging + self.fees + self.commissions


def _spent(uow: UnitOfWork, money: Converter, schedule: FeeSchedule, orders: list[Order]) -> _Spent:
    spent = _Spent()
    for order in orders:
        spent.commissions += money(order.commission_amount, order.currency)
        charged = order.total + order.tax_total  # Stripe's fee is on the whole charge
        spent.fees += money(convert(charged, schedule.rate) + schedule.fixed, order.currency)
        for item in order.items:
            spent.cost += money.cost(order, item.unit_cost * item.quantity, item.cost_currency)
            spent.shipping += _shipping(uow, money, order, item)
        for plan in order.bundle_plans:
            for row in plan.packaging:
                each = Decimal(str(row.get("cost", "0")))
                spent.packaging += money.cost(
                    order, each * plan.quantity, str(row.get("cost_currency", order.currency))
                )
    return spent


def left_to_shop(
    uow: UnitOfWork, money: Converter, schedule: FeeSchedule, orders: list[Order]
) -> Decimal:
    """What these orders leave once everyone is paid, refunds taken off."""

    refunds = uow.stats.refunded([o.id for o in orders])
    kept = sum((money(o.total - refunds.get(o.id, ZERO), o.currency) for o in orders), ZERO)
    return kept - _spent(uow, money, schedule, orders).total


def _gifts(uow: UnitOfWork, start: date, end: date) -> list[SellerReward]:
    """Gifts offered in the period: they count when offered, like a cost."""

    first, last = datetime.combine(start, time.min), datetime.combine(end, time.max)
    return [r for r in uow.list_all(SellerReward) if first <= r.created_at <= last]


def _summary(
    uow: UnitOfWork,
    money: Converter,
    schedule: FeeSchedule,
    orders: list[Order],
    start: date,
    end: date,
) -> dict[str, object]:
    revenue = sum((money(o.total, o.currency) for o in orders), ZERO)
    items = [(o, item) for o in orders for item in o.items]
    goods = sum((money(i.unit_price * i.quantity, o.currency) for o, i in items), ZERO)
    spent = _spent(uow, money, schedule, orders)
    first, last = datetime.combine(start, time.min), datetime.combine(end, time.max)
    refunds = sum((money(amount, code) for amount, code in uow.stats.refunds(first, last)), ZERO)
    gifts = sum((money(reward_cost(r), CURRENCY) for r in _gifts(uow, start, end)), ZERO)
    gross = goods - spent.cost - spent.shipping
    customers = uow.stats.new_customers(first, last)
    return {
        "revenue": f"{revenue:.2f}",
        "orders": len(orders),
        "average_order": f"{(revenue / len(orders) if orders else ZERO):.2f}",
        "items_sold": sum(i.quantity for _, i in items),
        "goods_revenue": f"{goods:.2f}",
        "supplier_cost": f"{spent.cost:.2f}",
        "commissions": f"{spent.commissions:.2f}",
        "gifts": f"{gifts:.2f}",
        "refunds": f"{refunds:.2f}",
        "supplier_shipping": f"{spent.shipping:.2f}",
        "packaging_cost": f"{spent.packaging:.2f}",
        # From the configured fee schedule: the processor's own invoice may differ.
        "payment_fees": f"{spent.fees:.2f}",
        # What the articles leave once the supplier is paid. Not a profit.
        "gross_margin": f"{gross:.2f}",
        # Before advertising, subscriptions, wages and taxes: not a net profit either.
        "margin_after_costs": f"{revenue - spent.total - gifts - refunds:.2f}",
        "new_customers": customers,
    }


def _series(
    money: Converter,
    orders: list[Order],
    start: date,
    end: date,
    amount: Callable[[Order], Decimal | None] = lambda o: o.total,
) -> list[dict[str, object]]:
    """One point per day up to three months, per month beyond."""

    monthly = (end - start).days > 92
    totals: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for order in orders:
        assert order.paid_at is not None
        day = order.paid_at.date()
        totals[day.strftime("%Y-%m") if monthly else day.isoformat()] += money(
            amount(order), order.currency
        )
    keys: list[str] = []
    cursor = start
    while cursor <= end:
        key = cursor.strftime("%Y-%m") if monthly else cursor.isoformat()
        if key not in keys:
            keys.append(key)
        cursor += timedelta(days=1)
    return [{"period": key, "revenue": f"{totals[key]:.2f}"} for key in keys]


def _top(lines: object) -> list[dict[str, object]]:
    """The TABLE_ROWS best-selling rows: already sorted by revenue."""

    assert isinstance(lines, list)
    return lines[:TABLE_ROWS]


def _is_perfume(variant: ProductVariant) -> bool:
    return variant.product.product_type is ProductType.FRAGRANCE


def _is_fashion(variant: ProductVariant) -> bool:
    return variant.product.product_type in FASHION_TYPES


def _has_items(uow: UnitOfWork, order: Order, keep: Callable[[ProductVariant], bool]) -> bool:
    return any(
        (variant := uow.get(ProductVariant, item.variant_id)) is not None and keep(variant)
        for item in order.items
    )


def _counts(
    uow: UnitOfWork, types: Collection[ProductType], limit: int
) -> tuple[dict[str, int], list[dict[str, object]]]:
    """Figures of now, and up to limit sellable variants that no supplier has in stock."""

    counts, unavailable = uow.stats.department_stock(types, limit)
    statuses, open_parts = uow.stats.department_orders(types, OPEN)

    def total(*wanted: OrderStatus) -> int:
        return sum(statuses.get(status, 0) for status in wanted)

    return counts | {
        "pending_orders": total(OrderStatus.PAID, OrderStatus.PROCESSING),
        "shipped_orders": total(OrderStatus.PARTIALLY_SHIPPED, OrderStatus.SHIPPED),
        # Payment refused before an order exists is not counted: nothing was charged.
        "blocked_orders": total(OrderStatus.REQUIRES_ATTENTION),
        "open_supplier_orders": open_parts,
    }, unavailable


def _supplier_performance(
    uow: UnitOfWork,
    orders: list[Order],
    sales: object,
    keep: Callable[[ProductVariant], bool] = _is_perfume,
) -> list[dict[str, object]]:
    """Sales of the department per supplier, with how its orders of the period ended."""

    names = {s.id: s.name for s in uow.list_all(Supplier)}
    counts: dict[str, dict[str, int]] = {}
    kept = {order.id for order in orders if _has_items(uow, order, keep)}
    for sub in uow.stats.supplier_orders(kept):
        row = counts.setdefault(
            names.get(sub.supplier_id, ""), {"supplier_orders": 0, "delivered": 0, "failed": 0}
        )
        row["supplier_orders"] += 1
        row["delivered"] += sub.status is SupplierOrderStatus.DELIVERED
        row["failed"] += sub.status in FAILED
    assert isinstance(sales, list)
    empty = {"supplier_orders": 0, "delivered": 0, "failed": 0}
    return [line | counts.get(str(line["label"]), empty) for line in sales]


def _tables(
    uow: UnitOfWork,
    money: Converter,
    orders: list[Order],
    keep: Callable[[ProductVariant], bool] | None = None,
    gifts: Iterable[SellerReward] = (),
) -> dict[str, object]:
    rows: dict[str, dict[object, _Row]] = {name: {} for name in DIMENSIONS}
    parties: dict[str, dict[int, _Party]] = {"customers": {}, "sellers": {}}

    def add(
        table: str, key: object, label: str, order: Order, qty: int, rev: Decimal, cost: Decimal
    ) -> None:
        row = rows[table].setdefault(key, _Row(label))
        row.orders.add(order.id)
        row.quantity += qty
        row.revenue += rev
        row.cost += cost

    for order in orders:
        assert order.paid_at is not None
        for table, key in (("customers", order.customer_id), ("sellers", order.seller_id)):
            if key is None:
                continue
            party = parties[table].get(key) or parties[table].setdefault(
                key, _customer(uow, key) if table == "customers" else _seller(uow, key)
            )
            party.orders += 1
            party.revenue += money(order.total, order.currency)
            party.commission += money(order.commission_amount, order.currency)
            party.last_order = max(party.last_order, order.paid_at.isoformat())
        for item in order.items:
            revenue = money(item.unit_price * item.quantity, order.currency)
            cost = money.cost(order, item.unit_cost * item.quantity, item.cost_currency)
            cost += _shipping(uow, money, order, item)
            figures = (order, item.quantity, revenue, cost)
            variant = uow.get(ProductVariant, item.variant_id)
            if keep is not None and (variant is None or not keep(variant)):
                continue
            country = str(order.shipping_address.get("country", ""))
            add("countries", country, country, *figures)
            if variant is not None:
                product = variant.product
                add("products", product.id, product.title, *figures)
                chain = _ancestry(uow, product.category)
                path = " › ".join(c.name for c in chain)
                add("categories", product.category_id, path, *figures)
                family = chain[0]
                add("families", family.id, family.name, *figures)
                add("types", product.product_type.value, product.product_type.value, *figures)
                add("brands", product.brand_id, product.brand.name, *figures)
            offer = uow.get(SupplierOffer, item.offer_id)
            if offer is not None:
                supplier = supplier_of(uow, offer)
                add("suppliers", supplier.id, supplier.name, *figures)

    sellers = parties["sellers"]
    for reward in gifts:  # a gift for an earlier quarter: the seller may have no sale now
        seller = sellers.get(reward.seller_id) or sellers.setdefault(
            reward.seller_id, _seller(uow, reward.seller_id)
        )
        seller.gifts += money(reward_cost(reward), CURRENCY)

    def ranked(lines: Iterable[_Row | _Party]) -> list[dict[str, object]]:
        return [line.view() for line in sorted(lines, key=lambda r: r.revenue, reverse=True)]

    tables: dict[str, object] = {name: ranked(t.values()) for name, t in rows.items()}
    tables.update((name, ranked(t.values())) for name, t in parties.items())
    return tables


def _seller_summary(money: Converter, orders: list[Order]) -> dict[str, object]:
    """Sales are the articles only, as the commission is: shipping is left out."""

    sales = sum((money(o.subtotal, o.currency) for o in orders), ZERO)
    commission = sum((money(o.commission_amount, o.currency) for o in orders), ZERO)
    return {
        "orders": len(orders),
        "items_sold": sum(item.quantity for o in orders for item in o.items),
        "sales": f"{sales:.2f}",
        "commission": f"{commission:.2f}",
        "average_commission": f"{(commission / len(orders) if orders else ZERO):.2f}",
    }


def _seller_products(
    uow: UnitOfWork, money: Converter, orders: list[Order]
) -> list[dict[str, object]]:
    """The order commission is shared as it was worked out, article by article."""

    rows: dict[object, _Row] = {}
    for order in orders:
        # By price for an order older than the commission kept per article.
        shares = [
            item.unit_price * item.quantity
            if item.commission_amount is None
            else item.commission_amount
            for item in order.items
        ]
        whole = sum(shares, ZERO)
        for item, share in zip(order.items, shares, strict=True):
            line = item.unit_price * item.quantity
            variant = uow.get(ProductVariant, item.variant_id)
            key, label = (
                (variant.product_id, variant.product.title) if variant else (item.title, item.title)
            )
            row = rows.setdefault(key, _Row(label))
            row.orders.add(order.id)
            row.quantity += item.quantity
            row.revenue += money(line, order.currency)
            if whole:
                row.commission += money(
                    (order.commission_amount or ZERO) * share / whole, order.currency
                )
    return [
        {
            "label": row.label,
            "orders": len(row.orders),
            "quantity": row.quantity,
            "sales": f"{row.revenue:.2f}",
            "commission": f"{row.commission:.2f}",
        }
        for row in sorted(rows.values(), key=lambda r: r.revenue, reverse=True)
    ]


def _customer(uow: UnitOfWork, customer_id: int) -> _Party:
    customer = uow.get(Customer, customer_id)
    if customer is None:
        return _Party(f"Client {customer_id}", "")
    return _Party(f"{customer.first_name} {customer.last_name}".strip(), customer.user.email)


def _seller(uow: UnitOfWork, seller_id: int) -> _Party:
    seller = uow.get(Seller, seller_id)
    if seller is None:
        return _Party(f"Vendeur {seller_id}", "")
    return _Party(seller.display_name, seller.user.email)


def _ancestry(uow: UnitOfWork, category: Category) -> list[Category]:
    """From the top-level family down to the category itself."""

    chain = [category]
    while chain[0].parent_id and len(chain) < 10:
        parent = uow.get(Category, chain[0].parent_id)
        if parent is None:
            break
        chain.insert(0, parent)
    return chain
