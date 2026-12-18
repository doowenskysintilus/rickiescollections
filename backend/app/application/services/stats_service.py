"""Sales figures for the dashboard: totals, a time series and one table per dimension."""

from collections import defaultdict
from collections.abc import Callable, Iterable
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services.currency_service import convert, find_rate
from app.application.services.media_service import supplier_of
from app.application.services.seller_service import EARNED
from app.core.exceptions.errors import NotFoundError
from app.domain.value_objects.statuses import RefundStatus
from app.infrastructure.persistence.models.catalog import Category, ProductVariant
from app.infrastructure.persistence.models.commerce import Order
from app.infrastructure.persistence.models.identity import Customer
from app.infrastructure.persistence.models.payments import Payment
from app.infrastructure.persistence.models.sellers import Seller
from app.infrastructure.persistence.models.suppliers import SupplierOffer

ZERO = Decimal("0.00")
DIMENSIONS = ("products", "categories", "families", "types", "brands", "suppliers")


class _Party:
    """A customer or a seller: orders paid and money brought in."""

    __slots__ = ("label", "email", "orders", "revenue", "commission", "last_order")

    def __init__(self, label: str, email: str) -> None:
        self.label, self.email = label, email
        self.orders = 0
        self.revenue = self.commission = ZERO
        self.last_order = ""

    def view(self) -> dict[str, object]:
        return {
            "label": self.label,
            "email": self.email,
            "orders": self.orders,
            "revenue": f"{self.revenue:.2f}",
            "commission": f"{self.commission:.2f}",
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
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    def report(self, start: date, end: date, currency: str) -> dict[str, object]:
        """Paid orders whose payment falls between start and end, both days included."""

        with self._uow() as uow:
            money = _Converter(uow, currency)
            # shortcut: reads every order, filter in SQL beyond ~20,000 orders
            orders = [o for o in uow.list_all(Order) if o.status in EARNED and o.paid_at]
            current = [o for o in orders if _within(o, start, end)]
            length = end - start + timedelta(days=1)
            previous = [o for o in orders if _within(o, start - length, start - timedelta(1))]
            report = {
                "start": start.isoformat(),
                "end": end.isoformat(),
                "currency": currency,
                "summary": _summary(uow, money, current, start, end),
                "previous": _summary(uow, money, previous, start - length, start - timedelta(1)),
                "series": _series(money, current, start, end),
                **_tables(uow, money, current),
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
            money = _Converter(uow, currency)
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


class _Converter:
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


def _within(order: Order, start: date, end: date) -> bool:
    assert order.paid_at is not None  # filtered by the caller
    return start <= order.paid_at.date() <= end


def _summary(
    uow: UnitOfWork, money: _Converter, orders: list[Order], start: date, end: date
) -> dict[str, object]:
    revenue = sum((money(o.total, o.currency) for o in orders), ZERO)
    goods = cost = commissions = ZERO
    quantity = 0
    for order in orders:
        commissions += money(order.commission_amount, order.currency)
        for item in order.items:
            quantity += item.quantity
            goods += money(item.unit_price * item.quantity, order.currency)
            cost += money(item.unit_cost * item.quantity, item.cost_currency)
    refunds = ZERO
    first, last = datetime.combine(start, time.min), datetime.combine(end, time.max)
    for payment in uow.list_all(Payment):
        for refund in payment.refunds:
            if refund.status is RefundStatus.SUCCEEDED and first <= refund.created_at <= last:
                refunds += money(refund.amount, payment.currency)
    customers = sum(1 for c in uow.list_all(Customer) if first <= c.created_at <= last)
    return {
        "revenue": f"{revenue:.2f}",
        "orders": len(orders),
        "average_order": f"{(revenue / len(orders) if orders else ZERO):.2f}",
        "items_sold": quantity,
        "goods_revenue": f"{goods:.2f}",
        "supplier_cost": f"{cost:.2f}",
        "commissions": f"{commissions:.2f}",
        "refunds": f"{refunds:.2f}",
        # Before payment fees, shipping paid to suppliers and taxes: those are not recorded.
        "gross_margin": f"{goods - cost - commissions - refunds:.2f}",
        "new_customers": customers,
    }


def _series(
    money: _Converter,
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


def _tables(uow: UnitOfWork, money: _Converter, orders: list[Order]) -> dict[str, object]:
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
            cost = money(item.unit_cost * item.quantity, item.cost_currency)
            figures = (order, item.quantity, revenue, cost)
            variant = uow.get(ProductVariant, item.variant_id)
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

    def ranked(lines: Iterable[_Row | _Party]) -> list[dict[str, object]]:
        return [line.view() for line in sorted(lines, key=lambda r: r.revenue, reverse=True)]

    tables: dict[str, object] = {name: ranked(t.values()) for name, t in rows.items()}
    tables.update((name, ranked(t.values())) for name, t in parties.items())
    return tables


def _seller_summary(money: _Converter, orders: list[Order]) -> dict[str, object]:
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
    uow: UnitOfWork, money: _Converter, orders: list[Order]
) -> list[dict[str, object]]:
    """The order commission is shared between its articles in proportion to their price."""

    rows: dict[object, _Row] = {}
    for order in orders:
        goods = sum((item.unit_price * item.quantity for item in order.items), ZERO)
        for item in order.items:
            line = item.unit_price * item.quantity
            variant = uow.get(ProductVariant, item.variant_id)
            key, label = (
                (variant.product_id, variant.product.title) if variant else (item.title, item.title)
            )
            row = rows.setdefault(key, _Row(label))
            row.orders.add(order.id)
            row.quantity += item.quantity
            row.revenue += money(line, order.currency)
            if goods:
                row.commission += money(
                    (order.commission_amount or ZERO) * line / goods, order.currency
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
