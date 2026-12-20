"""Quarterly gifts for the best sellers: the ranking proposes, an administrator decides.

Two rankings, by number of sales or by revenue. A seller gets one gift a quarter at most.
"""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from app.application.dto.commerce import RewardInput, RewardQuery, RewardUpdate
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.notification_service import REWARD
from app.application.services.seller_service import EARNED
from app.application.services.stats_service import Converter
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.value_objects.statuses import PaymentStatus, ProductStatus, RefundStatus
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.catalog import Product
from app.infrastructure.persistence.models.payments import Payment
from app.infrastructure.persistence.models.sellers import Seller, SellerReward
from app.infrastructure.persistence.models.system import Notification

WINNERS = 3
MIN_ORDERS = 5
# Late returns come back after the quarter: the ranking is final once they had time to.
WAIT = timedelta(days=15)
CURRENCY = "CAD"
QUARTERS_SHOWN = 8


class RewardService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    def overview(self, query: RewardQuery) -> dict[str, object]:
        today = datetime.now(UTC).date()
        quarters = [_quarter_start(today)]
        while len(quarters) < QUARTERS_SHOWN:
            quarters.append(_quarter_start(quarters[-1] - timedelta(1)))
        start = query.period or quarters[1]  # the last finished quarter
        with self._uow() as uow:
            money = Converter(uow, CURRENCY)
            rewards = uow.list_all(SellerReward)
            given = {r.seller_id for r in rewards if r.period_start == start}
            ranking = [
                {
                    "place": place,
                    "seller_id": seller.id,
                    "display_name": seller.display_name,
                    "email": seller.user.email,
                    "orders": orders,
                    "revenue": f"{revenue:.2f}",
                    "eligible": place <= WINNERS and orders >= MIN_ORDERS,
                    "rewarded": seller.id in given,
                }
                for place, (seller, orders, revenue) in enumerate(
                    _ranking(uow, money, start, query.basis), 1
                )
            ]
            rewards.sort(key=lambda r: (r.delivered_at is None, r.created_at), reverse=True)
            return {
                "start": start.isoformat(),
                "end": _quarter_end(start).isoformat(),
                "opens_on": _opens_on(start).isoformat(),
                "open": today >= _opens_on(start),
                "basis": query.basis,
                "quarters": [quarter.isoformat() for quarter in quarters],
                "winners": WINNERS,
                "min_orders": MIN_ORDERS,
                "currency": CURRENCY,
                "missing_rates": sorted(money.missing),
                "ranking": ranking,
                "rewards": [
                    {
                        **reward_view(reward),
                        "display_name": reward.seller.display_name,
                        "email": reward.seller.user.email,
                        "orders": reward.orders,
                        "revenue": f"{reward.revenue:.2f}",
                    }
                    for reward in rewards
                ],
                "gifts": [
                    {"id": product.id, "title": product.title}
                    for product in sorted(uow.catalog.all_published(), key=lambda p: p.title)
                ],
            }

    def mine(self, user_id: int) -> list[dict[str, object]]:
        with self._uow() as uow:
            seller = uow.sellers.by_user(user_id)
            rewards = uow.find(SellerReward, seller_id=seller.id) if seller else []
            rewards.sort(key=lambda r: r.period_start, reverse=True)
            return [reward_view(reward) for reward in rewards]

    def award(self, data: RewardInput, actor_id: int) -> int:
        """The ranking is computed again here: what the page showed is never trusted."""

        with self._uow() as uow:
            if datetime.now(UTC).date() < _opens_on(data.period):
                raise _refused("reward_not_open", "Returns of this quarter may still come in.")
            if uow.find(SellerReward, seller_id=data.seller_id, period_start=data.period):
                raise _refused("reward_exists", "This seller already has a gift this quarter.")
            best = _ranking(uow, Converter(uow, CURRENCY), data.period, data.basis)[:WINNERS]
            place, won = next(
                ((i, row) for i, row in enumerate(best, 1) if row[0].id == data.seller_id),
                (0, None),
            )
            if won is None or won[1] < MIN_ORDERS:
                raise _refused("reward_not_eligible", "This seller is not among the winners.")
            gift = uow.get(Product, data.product_id)
            if gift is None or gift.deleted_at or gift.status is not ProductStatus.PUBLISHED:
                raise NotFoundError("Product", str(data.product_id))
            seller, orders, revenue = won
            reward = SellerReward(
                seller_id=seller.id,
                period_start=data.period,
                basis=data.basis,
                place=place,
                orders=orders,
                revenue=revenue,
                product_id=gift.id,
                gift=gift.title,
                gift_en=gift.title_en or gift.title,
            )
            uow.add(reward)
            uow.flush()
            uow.add(
                Notification(
                    user_id=seller.user_id,
                    kind=REWARD,
                    payload=reward_view(reward),
                    dedupe_key=_mail_key(reward),
                )
            )
            audit.record(
                uow, actor_id, "reward.given", "seller_reward", reward.id, seller_id=seller.id
            )
            return reward.id

    def set_delivered(self, reward_id: int, data: RewardUpdate, actor_id: int) -> None:
        with self._uow() as uow:
            reward = _reward(uow, reward_id)
            reward.delivered_at = utcnow() if data.delivered else None
            audit.record(
                uow,
                actor_id,
                "reward.updated",
                "seller_reward",
                reward_id,
                delivered=data.delivered,
            )

    def cancel(self, reward_id: int, actor_id: int) -> None:
        """For a wrong gift, before it is handed over. An e-mail still waiting is not sent."""

        with self._uow() as uow:
            reward = _reward(uow, reward_id)
            if reward.delivered_at is not None:
                raise _refused("reward_delivered", "This gift was already handed over.")
            for mail in uow.find(Notification, dedupe_key=_mail_key(reward)):
                uow.delete(mail)
            audit.record(
                uow,
                actor_id,
                "reward.cancelled",
                "seller_reward",
                reward_id,
                seller_id=reward.seller_id,
                gift=reward.gift,
            )
            uow.delete(reward)


def reward_view(reward: SellerReward) -> dict[str, object]:
    """What the winner may read too."""

    return {
        "id": reward.id,
        "start": reward.period_start.isoformat(),
        "basis": reward.basis,
        "place": reward.place,
        "gift": reward.gift,
        "gift_en": reward.gift_en,
        "delivered": reward.delivered_at is not None,
    }


def _ranking(
    uow: UnitOfWork, money: Converter, start: date, basis: str
) -> list[tuple[Seller, int, Decimal]]:
    """Active sellers with paid sales, best first. Articles only, refunded ones taken off."""

    refunded: dict[int, Decimal] = {}
    for status in (PaymentStatus.REFUNDED, PaymentStatus.PARTIALLY_REFUNDED):
        for payment in uow.find(Payment, status=status):
            back = sum(
                (r.amount for r in payment.refunds if r.status is RefundStatus.SUCCEEDED),
                Decimal("0.00"),
            )
            refunded[payment.order_id] = refunded.get(payment.order_id, Decimal("0.00")) + back

    totals: dict[int, tuple[int, Decimal]] = {}
    for order in uow.stats.paid_orders(start, _quarter_end(start), EARNED):
        kept = order.subtotal - refunded.get(order.id, Decimal("0.00"))
        if order.seller_id is None or kept <= 0:
            continue
        orders, revenue = totals.get(order.seller_id, (0, Decimal("0.00")))
        totals[order.seller_id] = (orders + 1, revenue + money(kept, order.currency))

    rows = [
        (seller, *totals[seller.id])
        for seller in uow.sellers.all()
        if seller.id in totals and seller.is_active and seller.user.is_active
    ]
    # The other figure decides between equals, then the older seller.
    rows.sort(key=lambda row: row[0].id)
    if basis == "REVENUE":
        return sorted(rows, key=lambda row: (row[2], row[1]), reverse=True)
    return sorted(rows, key=lambda row: (row[1], row[2]), reverse=True)


def _quarter_start(day: date) -> date:
    return date(day.year, (day.month - 1) // 3 * 3 + 1, 1)


def _quarter_end(start: date) -> date:
    # 100 days after its first day is always in the next quarter.
    return _quarter_start(start + timedelta(days=100)) - timedelta(1)


def _opens_on(start: date) -> date:
    return _quarter_end(start) + WAIT


def _mail_key(reward: SellerReward) -> str:
    return f"{REWARD}:{reward.id}"


def _reward(uow: UnitOfWork, reward_id: int) -> SellerReward:
    reward = uow.get(SellerReward, reward_id)
    if reward is None:
        raise NotFoundError("Reward", str(reward_id))
    return reward


def _refused(code: str, detail: str) -> ApplicationError:
    return ApplicationError(code, detail, status_code=409)
