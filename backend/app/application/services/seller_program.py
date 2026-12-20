"""Seller classes: thresholds, commission and quarterly gift, and where each seller stands.

The rules are versioned by quarter: a change made today applies from the next one, so nobody
sees a promise move while working for it.
"""

from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.application.dto.commerce import SellerClass, SellerProgram
from app.application.interfaces.unit_of_work import UnitOfWork
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.commerce import Order
from app.infrastructure.persistence.models.sellers import (
    SellerClassChange,
    SellerProgramVersion,
    SellerReward,
)

CURRENCY = "CAD"
CENT = Decimal("0.01")
ZERO = Decimal("0.00")
# Late returns come back after the quarter: its results are final once they had time to.
WAIT = timedelta(days=15)
RISE, DROP, MANUAL = "RISE", "DROP", "MANUAL"

Money = Callable[[Decimal | None, str], Decimal]


def _class(
    key: int, names: str, orders: int, revenue: int, commission: int, gift: tuple[int, int]
) -> SellerClass:
    name, name_en = names.split("/")
    return SellerClass(
        key=key,
        name=name,
        name_en=name_en,
        orders=orders,
        revenue=Decimal(revenue),
        commission=Decimal(commission),
        gift_min=Decimal(gift[0]),
        gift_max=Decimal(gift[1]),
        gradual=key > 3,
    )


# In force until an administrator saves other ones.
DEFAULT = SellerProgram(
    classes=[
        _class(1, "Bronze/Bronze", 0, 0, 5, (0, 0)),
        _class(2, "Argent/Silver", 15, 900, 6, (15, 45)),
        _class(3, "Or/Gold", 45, 3000, 7, (45, 90)),
        _class(4, "Platine/Platinum", 90, 6500, 8, (90, 180)),
        _class(5, "Diamant/Diamond", 180, 14000, 9, (180, 360)),
        _class(6, "Élite/Elite", 350, 30000, 10, (360, 600)),
    ]
)


def reward_cost(reward: SellerReward) -> Decimal:
    """What the gift costs the shop. Until the seller chooses, the cash: the most it can cost."""

    if reward.cash_due is None:
        return reward.cash
    cost = reward.cash_due
    for pick in reward.picks:
        # Chosen before the cost was kept: no article offered costs more than this share.
        ceiling = Decimal(str(pick.get("price") or 0)) * reward.article_share / 100
        cost += Decimal(str(pick["cost"])) if "cost" in pick else ceiling
    return cost


def quarter_start(day: date) -> date:
    return date(day.year, (day.month - 1) // 3 * 3 + 1, 1)


def quarter_end(start: date) -> date:
    return next_quarter(start) - timedelta(1)


def next_quarter(start: date) -> date:
    # 100 days after its first day is always in the next quarter.
    return quarter_start(start + timedelta(days=100))


def opens_on(start: date) -> date:
    """The day the results of a quarter are final: classes go down, gifts can be given."""

    return quarter_end(start) + WAIT


def program_at(uow: UnitOfWork, day: date) -> SellerProgram:
    versions = [v for v in uow.list_all(SellerProgramVersion) if v.starts_on <= day]
    if not versions:
        return DEFAULT
    return SellerProgram.model_validate(max(versions, key=lambda v: (v.starts_on, v.id)).content)


def upcoming(uow: UnitOfWork, today: date) -> SellerProgram | None:
    """The rules saved for the next quarter, when they were changed."""

    versions = [v for v in uow.list_all(SellerProgramVersion) if v.starts_on > today]
    if not versions:
        return None
    return SellerProgram.model_validate(max(versions, key=lambda v: v.id).content)


def highest_commission(uow: UnitOfWork) -> Decimal:
    """As a fraction of the price. Prices and sales must hold for the best paid seller."""

    today = utcnow().date()
    programs = (program_at(uow, today), upcoming(uow, today))
    return max(c.commission for p in programs if p for c in p.classes) / 100


def history(uow: UnitOfWork) -> dict[int, list[SellerClassChange]]:
    """Every seller's class changes, oldest first."""

    changes: dict[int, list[SellerClassChange]] = defaultdict(list)
    for change in sorted(uow.list_all(SellerClassChange), key=lambda c: c.id):
        changes[change.seller_id].append(change)
    return changes


def level(program: SellerProgram, changes: Sequence[SellerClassChange]) -> int:
    """The position of the seller's class. No change yet: the first class."""

    if not changes:
        return 0
    last = changes[-1]
    for position, each in enumerate(program.classes):
        if each.key == last.class_key:
            return position
    # The class was deleted: the closest remaining one that asks no more.
    return max(i for i, c in enumerate(program.classes) if i == 0 or c.orders <= last.class_orders)


def class_of(uow: UnitOfWork, seller_id: int, today: date) -> SellerClass:
    changes = sorted(uow.find(SellerClassChange, seller_id=seller_id), key=lambda c: c.id)
    program = program_at(uow, today)
    return program.classes[level(program, changes)]


@dataclass(slots=True)
class Results:
    """A seller's quarter: articles only, without shipping or what was refunded."""

    orders: int = 0
    items: int = 0  # at or above the price that counts for the gift
    revenue: Decimal = ZERO
    paid: int = 0
    refunded: int = 0

    def meets(self, goal: SellerClass) -> bool:
        return self.orders >= goal.orders and self.revenue >= goal.revenue

    def over_refunded(self, program: SellerProgram) -> bool:
        return self.refunded * 100 > self.paid * program.max_refunded

    def missing(self, goal: SellerClass) -> dict[str, object]:
        return {
            "orders_left": max(0, goal.orders - self.orders),
            "revenue_left": f"{max(ZERO, goal.revenue - self.revenue):.2f}",
        }


def results(
    uow: UnitOfWork, money: Money, orders: list[Order], program: SellerProgram
) -> defaultdict[int, Results]:
    """Per seller, from paid orders."""

    totals: defaultdict[int, Results] = defaultdict(Results)
    sold = [o for o in orders if o.seller_id is not None]
    refunds = uow.stats.refunded([o.id for o in sold])
    for order in sold:
        assert order.seller_id is not None
        row = totals[order.seller_id]
        row.paid += 1
        back = refunds.get(order.id, ZERO)
        row.refunded += back > 0
        kept = order.subtotal - back
        if kept <= 0:
            continue
        row.orders += 1
        row.revenue += money(kept, order.currency)
        items = sum(
            i.quantity
            for i in order.items
            if money(i.unit_price, order.currency) >= program.item_price
        )
        # A refund does not always name its article: the same share of them is taken off.
        row.items += int(items * kept / order.subtotal)
    return totals


@dataclass(frozen=True, slots=True)
class Gift:
    earned_by: SellerClass
    revenue_bonus: Decimal
    item_bonus: Decimal
    cash: Decimal
    articles: Decimal


def gift_for(program: SellerProgram, quarter: Results) -> Gift | None:
    """From the best class whose two minimums were really met that quarter."""

    best = [c for c in program.classes if quarter.meets(c)][-1]
    revenue = (quarter.revenue - best.revenue) * program.revenue_bonus / 100
    items = max(0, quarter.items - best.orders) * program.item_bonus
    cash = min(best.gift_max, best.gift_min + revenue + items).quantize(CENT, ROUND_HALF_UP)
    if cash <= 0:
        return None
    articles = (cash * 100 / program.article_share).quantize(Decimal(1), ROUND_HALF_UP)
    return Gift(best, revenue.quantize(CENT, ROUND_HALF_UP), items, cash, articles)


def line_commission(
    line: Decimal, cost: Decimal | None, fees: Decimal, percent: Decimal, cap: Decimal
) -> Decimal:
    """A share of the line, never more than `cap` % of what it leaves the shop.

    An unknown cost (no exchange rate) leaves the promised percentage.
    """

    full = line * percent / 100
    if cost is not None:
        full = min(full, max(ZERO, line - cost - fees) * cap / 100)
    return full.quantize(CENT, ROUND_HALF_UP)


def refund_commission(order: Order, refunded: Decimal) -> None:
    """The seller keeps the commission on what the customer kept."""

    if order.commission_amount is None or order.subtotal <= 0:
        return
    parts = [i.commission_amount for i in order.items]
    if any(p is None for p in parts):  # sold before commissions were kept per article
        full = order.subtotal * (order.commission_percent or ZERO) / 100
    else:
        full = sum((p for p in parts if p is not None), ZERO)
    kept = max(ZERO, order.subtotal - refunded) / order.subtotal
    order.commission_amount = (full * kept).quantize(CENT, ROUND_HALF_UP)
