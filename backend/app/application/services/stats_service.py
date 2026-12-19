"""Sales figures for the dashboard: totals, a time series and one table per dimension."""

from collections import defaultdict
from collections.abc import Callable, Iterable
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services.currency_service import convert, find_rate
from app.application.services.media_service import supplier_of
from app.application.services.pricing_service import FeeSchedule
from app.application.services.seller_service import EARNED
from app.core.exceptions.errors import NotFoundError
from app.domain.value_objects.statuses import (
    FASHION_TYPES,
    OrderStatus,
    ProductType,
    RefundStatus,
    SupplierOrderStatus,
)
from app.infrastructure.persistence.models.catalog import Category, ProductVariant
from app.infrastructure.persistence.models.commerce import Order, OrderItem
from app.infrastructure.persistence.models.fulfillment import ReturnRequest, SupplierOrder
from app.infrastructure.persistence.models.identity import Customer
from app.infrastructure.persistence.models.payments import Payment
from app.infrastructure.persistence.models.sellers import Seller
from app.infrastructure.persistence.models.suppliers import Supplier, SupplierOffer

ZERO = Decimal("0.00")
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
    def __init__(self, uow_factory: UnitOfWorkFactory, fees: FeeSchedule) -> None:
        self._uow = uow_factory
        self._fees = fees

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
                "summary": _summary(uow, money, self._fees, current, start, end),
                "previous": _summary(
                    uow, money, self._fees, previous, start - length, start - timedelta(1)
                ),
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

    def fragrance_report(self, start: date, end: date, currency: str) -> dict[str, object]:
        """The perfume dashboard: stock and order counts now, sales over the period."""

        with self._uow() as uow:
            money = _Converter(uow, currency)
            orders = [o for o in uow.list_all(Order) if o.status in EARNED and o.paid_at]
            current = [o for o in orders if _within(o, start, end)]
            tables = _tables(uow, money, current, keep=_is_perfume)
            counts, _ = _counts(uow, frozenset({ProductType.FRAGRANCE}), _is_perfume)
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
            money = _Converter(uow, currency)
            orders = [o for o in uow.list_all(Order) if o.status in EARNED and o.paid_at]
            current = [o for o in orders if _within(o, start, end)]
            tables = _tables(uow, money, current, keep=_is_fashion)
            counts, unavailable = _counts(uow, FASHION_TYPES, _is_fashion)
            returns = _fashion_returns(uow)
            counts["open_returns"] = sum(r["status"] == "REQUESTED" for r in returns)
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
                **{
                    name: tables[name] for name in ("products", "brands", "categories", "countries")
                },
                "suppliers": _supplier_performance(uow, current, tables["suppliers"], _is_fashion),
                "unavailable": unavailable[:100],
                "return_reasons": _return_reasons(returns, start, end),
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

    def cost(self, order: Order, amount: Decimal, currency: str) -> Decimal:
        """A supplier cost, at the rate kept with the order: a later one does not change it."""

        frozen = (order.exchange_rates or {}).get(currency)
        if frozen is None or currency == self._currency:
            return self(amount, currency)
        return self(convert(amount, Decimal(frozen)), order.currency)


def _shipping(uow: UnitOfWork, money: _Converter, order: Order, item: OrderItem) -> Decimal:
    """What the supplier asked to ship the line. Older orders did not keep it: today's price."""

    if item.unit_shipping is not None:
        return money.cost(order, item.unit_shipping * item.quantity, item.cost_currency)
    offer = uow.get(SupplierOffer, item.offer_id)
    return money(offer.shipping_cost * item.quantity, offer.currency) if offer else ZERO


def _within(order: Order, start: date, end: date) -> bool:
    assert order.paid_at is not None  # filtered by the caller
    return start <= order.paid_at.date() <= end


def _summary(
    uow: UnitOfWork,
    money: _Converter,
    schedule: FeeSchedule,
    orders: list[Order],
    start: date,
    end: date,
) -> dict[str, object]:
    revenue = sum((money(o.total, o.currency) for o in orders), ZERO)
    goods = cost = shipping = packaging = fees = commissions = ZERO
    quantity = 0
    for order in orders:
        commissions += money(order.commission_amount, order.currency)
        charged = order.total + order.tax_total  # Stripe's fee is on the whole charge
        fees += money(convert(charged, schedule.rate) + schedule.fixed, order.currency)
        for item in order.items:
            quantity += item.quantity
            goods += money(item.unit_price * item.quantity, order.currency)
            cost += money.cost(order, item.unit_cost * item.quantity, item.cost_currency)
            shipping += _shipping(uow, money, order, item)
        for plan in order.bundle_plans:
            for row in plan.packaging:
                each = Decimal(str(row.get("cost", "0")))
                packaging += money.cost(
                    order, each * plan.quantity, str(row.get("cost_currency", order.currency))
                )
    refunds = ZERO
    first, last = datetime.combine(start, time.min), datetime.combine(end, time.max)
    for payment in uow.list_all(Payment):
        for refund in payment.refunds:
            if refund.status is RefundStatus.SUCCEEDED and first <= refund.created_at <= last:
                refunds += money(refund.amount, payment.currency)
    gross = goods - cost - shipping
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
        "supplier_shipping": f"{shipping:.2f}",
        "packaging_cost": f"{packaging:.2f}",
        # From the configured fee schedule: the processor's own invoice may differ.
        "payment_fees": f"{fees:.2f}",
        # What the articles leave once the supplier is paid. Not a profit.
        "gross_margin": f"{gross:.2f}",
        # Before advertising, subscriptions, wages and taxes: not a net profit either.
        "margin_after_costs": (
            f"{revenue - cost - shipping - packaging - fees - commissions - refunds:.2f}"
        ),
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
    uow: UnitOfWork, types: frozenset[ProductType], keep: Callable[[ProductVariant], bool]
) -> tuple[dict[str, int], list[dict[str, object]]]:
    """Figures of now, and the sellable variants that no supplier has in stock."""

    products = [p for p in uow.catalog.all_published() if p.product_type in types]
    out = 0
    suppliers: set[int] = set()
    unavailable: list[dict[str, object]] = []
    for product in products:
        stocked = False
        for variant in product.variants:
            if not variant.is_active or variant.deleted_at is not None:
                continue
            offers = uow.catalog.active_offers(variant.id)
            suppliers |= {o.supplier_product.supplier_id for o in offers}
            if any(o.stock_quantity > 0 for o in offers):
                stocked = True
                continue
            unavailable.append(
                {
                    "product_id": product.id,
                    "product": product.title,
                    "sku": variant.sku,
                    "variant": variant.name,
                    "size": (variant.attributes or {}).get("size"),
                    "color": variant.color,
                    "offers": len(offers),
                }
            )
        out += not stocked
    # shortcut: reads every order, filter in SQL beyond ~20,000 orders
    orders = [o for o in uow.list_all(Order) if _has_items(uow, o, keep)]
    statuses = [o.status for o in orders]
    supplier_orders = [s for o in orders for s in uow.find(SupplierOrder, order_id=o.id)]
    return {
        "active_products": len(products),
        "out_of_stock": out,
        "unavailable_variants": len(unavailable),
        "active_suppliers": len(suppliers),
        "pending_orders": sum(s in (OrderStatus.PAID, OrderStatus.PROCESSING) for s in statuses),
        "shipped_orders": sum(
            s in (OrderStatus.PARTIALLY_SHIPPED, OrderStatus.SHIPPED) for s in statuses
        ),
        # Payment refused before an order exists is not counted: nothing was charged.
        "blocked_orders": sum(s is OrderStatus.REQUIRES_ATTENTION for s in statuses),
        "open_supplier_orders": sum(s.status in OPEN for s in supplier_orders),
    }, unavailable


def _fashion_returns(uow: UnitOfWork) -> list[dict[str, object]]:
    """Return requests on fashion lines, whatever their date."""

    # shortcut: reads every return request, filter in SQL beyond ~20,000 requests
    found: list[dict[str, object]] = []
    for request in uow.list_all(ReturnRequest):
        item = uow.get(OrderItem, request.order_item_id)
        variant = uow.get(ProductVariant, item.variant_id) if item else None
        if variant is not None and _is_fashion(variant):
            found.append(
                {
                    "status": request.status.value,
                    "reason": request.reason.value,
                    "day": request.created_at.date(),
                }
            )
    return found


def _return_reasons(
    returns: list[dict[str, object]], start: date, end: date
) -> list[dict[str, object]]:
    """Requests made over the period, by reason: most frequent first."""

    counts: dict[str, int] = defaultdict(int)
    for row in returns:
        day = row["day"]
        assert isinstance(day, date)
        if start <= day <= end:
            counts[str(row["reason"])] += 1
    return [
        {"reason": reason, "requests": n}
        for reason, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    ]


def _supplier_performance(
    uow: UnitOfWork,
    orders: list[Order],
    sales: object,
    keep: Callable[[ProductVariant], bool] = _is_perfume,
) -> list[dict[str, object]]:
    """Sales of the department per supplier, with how its orders of the period ended."""

    names = {s.id: s.name for s in uow.list_all(Supplier)}
    counts: dict[str, dict[str, int]] = {}
    for order in orders:
        if not _has_items(uow, order, keep):
            continue
        for sub in uow.find(SupplierOrder, order_id=order.id):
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
    money: _Converter,
    orders: list[Order],
    keep: Callable[[ProductVariant], bool] | None = None,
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
