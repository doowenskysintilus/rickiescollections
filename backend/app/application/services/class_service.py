"""Moving sellers between classes, and what they and the administrator see of it.

Up: every night, on the figures of the current quarter. Down: once a quarter, one class at a
time, 15 days after its end.
"""

from datetime import date, timedelta
from decimal import Decimal

from app.application.dto.commerce import SellerClass, SellerClassUpdate, SellerProgram
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.notification_service import RISK
from app.application.services.pricing_service import FeeSchedule
from app.application.services.reward_service import reward_cost
from app.application.services.seller_program import (
    CURRENCY,
    DROP,
    MANUAL,
    RISE,
    ZERO,
    Results,
    gift_for,
    history,
    level,
    next_quarter,
    opens_on,
    program_at,
    quarter_end,
    quarter_start,
    results,
    upcoming,
)
from app.application.services.seller_service import EARNED
from app.application.services.stats_service import Converter, left_to_shop
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.commerce import Order
from app.infrastructure.persistence.models.sellers import (
    Seller,
    SellerClassChange,
    SellerProgramVersion,
    SellerReward,
)
from app.infrastructure.persistence.models.system import Notification, StoreSetting

WARNING = timedelta(days=30)
YEAR = timedelta(days=365)
CHECKED = "sellers_checked"  # the last quarter whose results moved sellers down


class ClassService:
    def __init__(self, uow_factory: UnitOfWorkFactory, fees: FeeSchedule) -> None:
        self._uow = uow_factory
        self._fees = fees

    # -- the rules --------------------------------------------------------------

    def rules(self) -> dict[str, object]:
        """Shown to anyone who sells or wonders about it."""

        today = utcnow().date()
        with self._uow() as uow:
            coming = upcoming(uow, today)
            return {
                **_public(program_at(uow, today)),
                "upcoming": _public(coming) if coming else None,
                "upcoming_on": next_quarter(today).isoformat(),
            }

    def settings(self) -> dict[str, object]:
        today = utcnow().date()
        with self._uow() as uow:
            program, coming = program_at(uow, today), upcoming(uow, today)
            changes = history(uow)
            counts = [0] * len(program.classes)
            for seller in uow.sellers.all():
                counts[level(program, changes[seller.id])] += seller.is_active
            return {
                "current": program.model_dump(mode="json"),
                "upcoming": coming.model_dump(mode="json") if coming else None,
                "upcoming_on": next_quarter(today).isoformat(),
                "sellers": counts,
            }

    def save(self, data: SellerProgram, actor_id: int) -> None:
        today = utcnow().date()
        with self._uow() as uow:
            used = {c.key or 0 for c in program_at(uow, today).classes}
            for version in uow.list_all(SellerProgramVersion):
                used |= {c.key or 0 for c in SellerProgram.model_validate(version.content).classes}
            known = [c.key for c in data.classes if c.key is not None]
            if len(set(known)) != len(known) or not used.issuperset(known):
                raise ApplicationError("unknown_class", "Unknown class.", status_code=422)
            # A deleted class keeps its number: past changes still point to it.
            following = max(used) + 1
            for each in data.classes:
                if each.key is None:
                    each.key, following = following, following + 1
            content = data.model_dump(mode="json")
            uow.add(
                SellerProgramVersion(
                    starts_on=next_quarter(today), content=content, set_by_user_id=actor_id
                )
            )
            audit.record(uow, actor_id, "seller_classes.updated", "seller_program", None, **content)

    # -- one seller -------------------------------------------------------------

    def standing(self, user_id: int) -> dict[str, object] | None:
        """The seller's class, what is missing for the next one, and the gift so far."""

        today = utcnow().date()
        start = quarter_start(today)
        with self._uow() as uow:
            seller = uow.sellers.by_user(user_id)
            if seller is None:
                return None
            program = program_at(uow, today)
            orders = [
                o
                for o in uow.find(Order, seller_id=seller.id)
                if o.status in EARNED and o.paid_at and o.paid_at.date() >= start
            ]
            quarter = results(uow, Converter(uow, CURRENCY), orders, program)[seller.id]
            changes = history(uow)[seller.id]
            place = level(program, changes)
            own = program.classes[place]
            following = program.classes[place + 1] if place + 1 < len(program.classes) else None
            gift = gift_for(program, quarter)
            return {
                **_names(own),
                "commission": str(own.commission),
                "currency": CURRENCY,
                "start": start.isoformat(),
                "end": quarter_end(start).isoformat(),
                "checked_on": opens_on(start).isoformat(),
                "orders": quarter.orders,
                "items": quarter.items,
                "revenue": f"{quarter.revenue:.2f}",
                "refund_blocked": quarter.over_refunded(program),
                "keep": quarter.missing(own) if place else None,
                "next": {
                    **_names(following),
                    **quarter.missing(following),
                    "commission": str(following.commission),
                    "must_wait": following.gradual and _held(program, changes, start) < place,
                }
                if following
                else None,
                "gift": {
                    **_names(gift.earned_by),
                    "base": str(gift.earned_by.gift_min),
                    "revenue_bonus": str(gift.revenue_bonus),
                    "item_bonus": f"{gift.item_bonus:.2f}",
                    "largest": str(gift.earned_by.gift_max),
                    "cash": str(gift.cash),
                    "articles": str(gift.articles),
                }
                if gift
                else None,
            }

    def set_class(self, seller_id: int, data: SellerClassUpdate, actor_id: int) -> None:
        """By hand. The nightly check leaves the seller there until the next quarter."""

        today = utcnow().date()
        with self._uow() as uow:
            if uow.get(Seller, seller_id) is None:
                raise NotFoundError("Seller", str(seller_id))
            program = program_at(uow, today)
            chosen = next((c for c in program.classes if c.key == data.class_key), None)
            if chosen is None:
                raise ApplicationError("unknown_class", "Unknown class.", status_code=422)
            _record(uow, seller_id, chosen, MANUAL, Results(), today, data.note)
            audit.record(
                uow,
                actor_id,
                "seller.class_set",
                "seller",
                seller_id,
                seller_class=chosen.name,
                note=data.note,
            )

    # -- the back office --------------------------------------------------------

    def sellers(self) -> dict[str, object]:
        today = utcnow().date()
        start = quarter_start(today)
        with self._uow() as uow:
            program, changes = program_at(uow, today), history(uow)
            money = Converter(uow, CURRENCY)
            year: dict[int, list[Order]] = {}
            for order in uow.stats.paid_orders(today - YEAR, today, EARNED):
                if order.seller_id is not None:
                    year.setdefault(order.seller_id, []).append(order)
            gifts: dict[int, Decimal] = {}
            for reward in uow.list_all(SellerReward):
                if reward.created_at.date() >= today - YEAR:
                    given = gifts.get(reward.seller_id, ZERO)
                    gifts[reward.seller_id] = given + reward_cost(reward)
            recent = [
                o for own in year.values() for o in own if o.paid_at and o.paid_at.date() >= start
            ]
            quarter = results(uow, money, recent, program)
            enough = program.classes[1].orders if len(program.classes) > 1 else 1
            items = []
            for seller in uow.sellers.all():
                past, figures = changes[seller.id], quarter[seller.id]
                place = level(program, past)
                left = left_to_shop(uow, money, self._fees, year.get(seller.id, []))
                left -= gifts.get(seller.id, ZERO)
                items.append(
                    {
                        "id": seller.id,
                        "slug": seller.slug,
                        "display_name": seller.display_name,
                        "email": seller.user.email,
                        "is_active": seller.is_active,
                        "class_key": program.classes[place].key,
                        "class_name": program.classes[place].name,
                        "commission": str(program.classes[place].commission),
                        "orders": figures.orders,
                        "revenue": f"{figures.revenue:.2f}",
                        "paid": figures.paid,
                        "refunded": figures.refunded,
                        # Judged on enough sales: one refund out of two says nothing.
                        "blocked": figures.over_refunded(program) and figures.paid >= enough,
                        "left": f"{left:.2f}",
                        "changes": [
                            {
                                "class_name": c.class_name,
                                "reason": c.reason,
                                "note": c.note,
                                "orders": c.orders,
                                "revenue": f"{c.revenue:.2f}",
                                "changed_on": c.changed_on.isoformat(),
                            }
                            for c in reversed(past[-10:])
                        ],
                    }
                )
            return {
                "items": items,
                "classes": [{"key": c.key, "name": c.name} for c in program.classes],
                "currency": CURRENCY,
                "missing_rates": sorted(money.missing),
            }

    # -- every night ------------------------------------------------------------

    def review(self, today: date | None = None) -> int:
        """Returns how many sellers changed class. Safe to run again the same day."""

        today = today or utcnow().date()
        start = quarter_start(today)
        with self._uow() as uow:
            money, changes = Converter(uow, CURRENCY), history(uow)
            active = [s for s in uow.sellers.all() if s.is_active and s.user.is_active]
            moved = self._lower(uow, money, active, changes, today)
            program = program_at(uow, today)
            quarter = results(uow, money, uow.stats.paid_orders(start, today, EARNED), program)
            for seller in active:
                past, figures = changes[seller.id], quarter[seller.id]
                place, target = level(program, past), _target(program, past, figures, start)
                if target > place and not figures.over_refunded(program):
                    reached = program.classes[target]
                    past.append(_record(uow, seller.id, reached, RISE, figures, today))
                    moved += 1
                elif (
                    place
                    and today >= quarter_end(start) - WARNING
                    and not figures.meets(program.classes[place])
                    and not _set_by_hand(past, start)
                ):
                    _warn(uow, seller, program, place, figures, start)
            return moved

    @staticmethod
    def _lower(
        uow: UnitOfWork,
        money: Converter,
        sellers: list[Seller],
        changes: dict[int, list[SellerClassChange]],
        today: date,
    ) -> int:
        """The results of the last finished quarter, judged once and by its own rules."""

        start = quarter_start(today)
        ended = quarter_start(start - timedelta(1))
        marks = [row for row in uow.list_all(StoreSetting) if row.key == CHECKED]
        if today < opens_on(ended) or (marks and marks[0].value == ended.isoformat()):
            return 0
        program = program_at(uow, ended)
        figures = results(
            uow, money, uow.stats.paid_orders(ended, quarter_end(ended), EARNED), program
        )
        moved = 0
        for seller in sellers:
            past = changes[seller.id]
            # Reached since then, or set by hand: kept until the next check.
            if _set_by_hand(past, ended) or (past and past[-1].changed_on >= start):
                continue
            place = level(program, past)
            if place and not figures[seller.id].meets(program.classes[place]):
                below = program.classes[place - 1]
                past.append(_record(uow, seller.id, below, DROP, figures[seller.id], today))
                moved += 1
        if marks:
            marks[0].value = ended.isoformat()
        else:
            uow.add(StoreSetting(key=CHECKED, value=ended.isoformat()))
        return moved


def _held(program: SellerProgram, changes: list[SellerClassChange], start: date) -> int:
    """The position of the class held when the quarter began."""

    return level(program, [c for c in changes if c.changed_on < start])


def _set_by_hand(changes: list[SellerClassChange], since: date) -> bool:
    return bool(changes and changes[-1].reason == MANUAL and changes[-1].changed_on >= since)


def _target(
    program: SellerProgram, changes: list[SellerClassChange], quarter: Results, start: date
) -> int:
    """How high the quarter's figures take the seller, refunds aside."""

    place = level(program, changes)
    if _set_by_hand(changes, start):
        return place
    held = _held(program, changes, start)
    while place + 1 < len(program.classes):
        goal = program.classes[place + 1]
        if not quarter.meets(goal) or (goal.gradual and held < place):
            break
        place += 1
    return place


def _record(
    uow: UnitOfWork,
    seller_id: int,
    reached: SellerClass,
    reason: str,
    quarter: Results,
    today: date,
    note: str = "",
) -> SellerClassChange:
    change = SellerClassChange(
        seller_id=seller_id,
        class_key=reached.key,
        class_name=reached.name,
        class_orders=reached.orders,
        reason=reason,
        note=note,
        orders=quarter.orders,
        revenue=quarter.revenue,
        changed_on=today,
    )
    uow.add(change)
    return change


def _warn(
    uow: UnitOfWork,
    seller: Seller,
    program: SellerProgram,
    place: int,
    quarter: Results,
    start: date,
) -> None:
    """One e-mail per quarter at most."""

    key = f"{RISK}:{seller.id}:{start.isoformat()}"
    if uow.find(Notification, dedupe_key=key):
        return
    own, below = program.classes[place], program.classes[place - 1]
    uow.add(
        Notification(
            user_id=seller.user_id,
            kind=RISK,
            payload={
                **_names(own),
                **quarter.missing(own),
                "below": below.name,
                "below_en": below.name_en,
                "end": quarter_end(start).isoformat(),
            },
            dedupe_key=key,
        )
    )


def _names(each: SellerClass) -> dict[str, object]:
    return {"class_name": each.name, "class_name_en": each.name_en}


def _public(program: SellerProgram) -> dict[str, object]:
    return {
        "classes": [
            {
                **_names(c),
                "orders": c.orders,
                "revenue": str(c.revenue),
                "commission": str(c.commission),
                "gift_min": str(c.gift_min),
                "gift_max": str(c.gift_max),
                "gradual": c.gradual,
            }
            for c in program.classes
        ],
        "max_refunded": str(program.max_refunded),
        "revenue_bonus": str(program.revenue_bonus),
        "item_bonus": str(program.item_bonus),
        "item_price": str(program.item_price),
        "article_share": str(program.article_share),
        "highest": str(max(c.commission for c in program.classes)),
        "currency": CURRENCY,
    }
