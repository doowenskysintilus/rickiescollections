"""Quarterly gifts: the seller's results give the amount, an administrator agrees, the seller
chooses cash or articles of the shop."""

from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

from app.application.dto.commerce import RewardChoice, RewardInput, RewardQuery, RewardUpdate
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.availability import sellable_variant
from app.application.services.currency_service import find_rate
from app.application.services.english_texts import english
from app.application.services.notification_service import REWARD
from app.application.services.price_view import fixed_prices, landed_cost, price_in
from app.application.services.seller_program import (
    CENT,
    CURRENCY,
    ZERO,
    Gift,
    Results,
    gift_for,
    opens_on,
    program_at,
    quarter_end,
    quarter_start,
    results,
)
from app.application.services.seller_service import EARNED
from app.application.services.stats_service import Converter
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.catalog import ProductVariant
from app.infrastructure.persistence.models.sellers import Seller, SellerReward
from app.infrastructure.persistence.models.system import Notification

CHOICE = timedelta(days=30)
QUARTERS_SHOWN = 8


class RewardService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    def overview(self, query: RewardQuery) -> dict[str, object]:
        today = utcnow().date()
        quarters = [quarter_start(today)]
        while len(quarters) < QUARTERS_SHOWN:
            quarters.append(quarter_start(quarters[-1] - timedelta(1)))
        start = query.period or quarters[1]  # the last finished quarter
        with self._uow() as uow:
            money = Converter(uow, CURRENCY)
            rewards = uow.list_all(SellerReward)
            given = {r.seller_id for r in rewards if r.period_start == start}
            rewards.sort(key=lambda r: (r.delivered_at is None, r.created_at), reverse=True)
            due = [
                {
                    "seller_id": seller.id,
                    "display_name": seller.display_name,
                    "email": seller.user.email,
                    "class_name": gift.earned_by.name,
                    "orders": quarter.orders,
                    "items": quarter.items,
                    "revenue": f"{quarter.revenue:.2f}",
                    "cash": str(gift.cash),
                    "articles": str(gift.articles),
                }
                for seller, quarter, gift in _earned(uow, money, start)
                if seller.id not in given
            ]
            return {
                "start": start.isoformat(),
                "end": quarter_end(start).isoformat(),
                "opens_on": opens_on(start).isoformat(),
                "open": today >= opens_on(start),
                "quarters": [quarter.isoformat() for quarter in quarters],
                "currency": CURRENCY,
                "missing_rates": sorted(money.missing),
                "due": due,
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
            }

    def mine(self, user_id: int) -> list[dict[str, object]]:
        with self._uow() as uow:
            seller = uow.sellers.by_user(user_id)
            rewards = uow.find(SellerReward, seller_id=seller.id) if seller else []
            rewards.sort(key=lambda r: r.period_start, reverse=True)
            return [reward_view(reward) for reward in rewards]

    def award(self, data: RewardInput, actor_id: int) -> int:
        """The amount is worked out again here: what the page showed is never trusted."""

        today = utcnow().date()
        with self._uow() as uow:
            if today < opens_on(data.period):
                raise _refused("reward_not_open", "Returns of this quarter may still come in.")
            if uow.find(SellerReward, seller_id=data.seller_id, period_start=data.period):
                raise _refused("reward_exists", "This seller already has a gift this quarter.")
            earned = _earned(uow, Converter(uow, CURRENCY), data.period)
            won = next((row for row in earned if row[0].id == data.seller_id), None)
            if won is None:
                raise _refused("reward_not_eligible", "This seller did not earn a gift.")
            seller, quarter, gift = won
            reward = SellerReward(
                seller_id=seller.id,
                period_start=data.period,
                class_name=gift.earned_by.name,
                class_name_en=gift.earned_by.name_en,
                orders=quarter.orders,
                items=quarter.items,
                revenue=quarter.revenue,
                cash=gift.cash,
                articles=gift.articles,
                article_share=program_at(uow, data.period).article_share,
                choose_by=today + CHOICE,
                picks=[],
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
                uow,
                actor_id,
                "reward.given",
                "seller_reward",
                reward.id,
                seller_id=seller.id,
                cash=str(gift.cash),
            )
            return reward.id

    def articles(self, user_id: int, reward_id: int) -> dict[str, object]:
        """What the seller may take. Nothing that would cost the shop more than the cash gift."""

        with self._uow() as uow:
            reward = _own(uow, user_id, uow.get(SellerReward, reward_id))
            # shortcut: every article is read and sent at once, search on the server past ~1000.
            found = []
            for product in uow.catalog.all_published() if reward.chosen_at is None else []:
                for variant in product.variants:
                    price = _offered(uow, reward, variant)
                    if price is not None:
                        image = product.images[0].url if product.images else None
                        found.append(
                            {"variant_id": variant.id, **_pick(variant, price), "image_url": image}
                        )
            found.sort(key=lambda row: (str(row["title"]), str(row["name"])))
            return {"reward": reward_view(reward), "items": found}

    def choose(self, user_id: int, reward_id: int, data: RewardChoice) -> None:
        with self._uow() as uow:
            reward = _own(uow, user_id, uow.lock(SellerReward, reward_id))
            if reward.chosen_at is not None:
                raise _refused("reward_chosen", "The choice was already made.")
            if utcnow().date() > reward.choose_by:
                raise _refused("reward_expired", "The time to choose is over.")
            picks, total = [], ZERO
            for variant_id in data.variant_ids:
                variant = uow.get(ProductVariant, variant_id)
                price = _offered(uow, reward, variant) if variant else None
                if variant is None or price is None:
                    raise _refused("reward_article", "An article is no longer offered.")
                cost = (landed_cost(uow, variant.id, CURRENCY) or price).quantize(
                    CENT, ROUND_HALF_UP
                )
                picks.append(_pick(variant, price) | {"sku": variant.sku, "cost": str(cost)})
                total += price
            if total > reward.articles:
                raise _refused("reward_too_dear", "The articles are worth more than the gift.")
            _settle(reward, picks, total)
            audit.record(
                uow, user_id, "reward.chosen", "seller_reward", reward_id, articles=len(picks)
            )

    def settle_expired(self, today: date | None = None) -> int:
        """Nobody loses a gift by staying silent: it goes to cash."""

        today = today or utcnow().date()
        with self._uow() as uow:
            late = [r for r in uow.find(SellerReward, chosen_at=None) if r.choose_by < today]
            for reward in late:
                _settle(reward, [], ZERO)
            return len(late)

    def set_delivered(self, reward_id: int, data: RewardUpdate, actor_id: int) -> None:
        with self._uow() as uow:
            reward = _reward(uow, reward_id)
            if reward.chosen_at is None:
                raise _refused("reward_waiting", "The seller has not chosen yet.")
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
        """For a mistake, before it is handed over. An e-mail still waiting is not sent."""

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
                cash=str(reward.cash),
            )
            uow.delete(reward)


def reward_view(reward: SellerReward) -> dict[str, object]:
    """What the seller may read too."""

    return {
        "id": reward.id,
        "start": reward.period_start.isoformat(),
        "class_name": reward.class_name,
        "class_name_en": reward.class_name_en,
        "cash": str(reward.cash),
        "articles": str(reward.articles),
        "article_share": str(reward.article_share),
        "currency": CURRENCY,
        "choose_by": reward.choose_by.isoformat(),
        "chosen": reward.chosen_at is not None,
        "cash_due": None if reward.cash_due is None else str(reward.cash_due),
        # What the shop pays its supplier stays with the shop.
        "picks": [{k: v for k, v in pick.items() if k != "cost"} for pick in reward.picks],
        "delivered": reward.delivered_at is not None,
    }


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


def _earned(uow: UnitOfWork, money: Converter, start: date) -> list[tuple[Seller, Results, Gift]]:
    """Active sellers with a gift for the quarter, the largest first."""

    program = program_at(uow, start)
    figures = results(uow, money, uow.stats.paid_orders(start, quarter_end(start), EARNED), program)
    rows = [
        (seller, figures[seller.id], gift)
        for seller in uow.sellers.all()
        if seller.is_active and seller.user.is_active
        if (gift := gift_for(program, figures[seller.id]))
    ]
    return sorted(rows, key=lambda row: (-row[2].cash, -row[1].revenue, row[0].id))


def _offered(uow: UnitOfWork, reward: SellerReward, variant: ProductVariant) -> Decimal | None:
    """The price of an article the seller may take, None when it is not offered."""

    if sellable_variant(uow, variant.id) is None:
        return None
    if not any(offer.stock_quantity > 0 for offer in uow.catalog.active_offers(variant.id)):
        return None
    if CURRENCY not in fixed_prices(variant) and not find_rate(uow, variant.currency, CURRENCY):
        return None
    price = price_in(uow, variant, CURRENCY).current
    cost = landed_cost(uow, variant.id, CURRENCY)
    if cost is None or price > reward.articles or cost * 100 > price * reward.article_share:
        return None
    return price


def _pick(variant: ProductVariant, price: Decimal) -> dict[str, object]:
    """Kept with the gift: the article may be renamed or repriced later."""

    product = variant.product
    return {
        "title": product.title,
        "title_en": product.title_en or product.title,
        "name": variant.name,
        "name_en": english(product, variant.name) or variant.name,
        "price": str(price),
    }


def _settle(reward: SellerReward, picks: list[dict[str, object]], total: Decimal) -> None:
    """What is not taken in articles is paid with the commission."""

    left = (reward.articles - total) * reward.article_share / 100
    cash = min(reward.cash, left.quantize(CENT, ROUND_HALF_UP)) if picks else reward.cash
    reward.picks, reward.cash_due, reward.chosen_at = picks, cash, utcnow()


def _own(uow: UnitOfWork, user_id: int, reward: SellerReward | None) -> SellerReward:
    seller = uow.sellers.by_user(user_id)
    if reward is None or seller is None or reward.seller_id != seller.id:
        raise NotFoundError("Reward", "")
    if not seller.is_active:
        raise _refused("seller_suspended", "This seller is suspended.")
    return reward


def _mail_key(reward: SellerReward) -> str:
    return f"{REWARD}:{reward.id}"


def _reward(uow: UnitOfWork, reward_id: int) -> SellerReward:
    reward = uow.get(SellerReward, reward_id)
    if reward is None:
        raise NotFoundError("Reward", str(reward_id))
    return reward


def _refused(code: str, detail: str) -> ApplicationError:
    return ApplicationError(code, detail, status_code=409)
