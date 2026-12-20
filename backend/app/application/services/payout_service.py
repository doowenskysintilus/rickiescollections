"""What the shop owes its sellers, and the payments it records. The money itself moves elsewhere."""

from collections import defaultdict
from dataclasses import dataclass
from decimal import Decimal

from app.application.dto.commerce import PayoutInput
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.seller_program import CURRENCY, ZERO
from app.application.services.seller_service import EARNED
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.infrastructure.persistence.models.commerce import Order
from app.infrastructure.persistence.models.sellers import Seller, SellerPayout, SellerReward


@dataclass(slots=True)
class Balance:
    orders: int = 0
    commission: Decimal = ZERO
    gifts: Decimal = ZERO
    paid: Decimal = ZERO

    @property
    def left(self) -> Decimal:
        """Below zero when an order already paid for is refunded later: the next sales cover it."""

        return self.commission + self.gifts - self.paid


def balances(uow: UnitOfWork, seller_id: int) -> dict[str, Balance]:
    """One per currency: commissions are owed in the currency of the sale."""

    found: dict[str, Balance] = defaultdict(Balance)
    for order in uow.find(Order, seller_id=seller_id):
        if order.status in EARNED:
            found[order.currency].orders += 1
            found[order.currency].commission += order.commission_amount or ZERO
    for reward in uow.find(SellerReward, seller_id=seller_id):
        if reward.cash_due:
            found[CURRENCY].gifts += reward.cash_due
    for payout in uow.find(SellerPayout, seller_id=seller_id):
        found[payout.currency].paid += payout.amount
    return dict(sorted(found.items()))


def account_view(uow: UnitOfWork, seller_id: int) -> dict[str, object]:
    """Read by the seller too."""

    payouts = uow.find(SellerPayout, seller_id=seller_id)
    payouts.sort(key=lambda p: (p.paid_on, p.id), reverse=True)
    return {
        "earnings": [
            {
                "currency": currency,
                "orders": each.orders,
                "commission": f"{each.commission:.2f}",
                "gifts": f"{each.gifts:.2f}",
                "paid": f"{each.paid:.2f}",
                "left": f"{each.left:.2f}",
            }
            for currency, each in balances(uow, seller_id).items()
        ],
        "payouts": [
            {
                "id": payout.id,
                "amount": f"{payout.amount:.2f}",
                "currency": payout.currency,
                "paid_on": payout.paid_on.isoformat(),
                "reference": payout.reference,
            }
            for payout in payouts
        ],
    }


class PayoutService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    def mine(self, user_id: int) -> dict[str, object]:
        with self._uow() as uow:
            seller = uow.sellers.by_user(user_id)
            return account_view(uow, seller.id) if seller else {"earnings": [], "payouts": []}

    def overview(self) -> dict[str, object]:
        """Every seller who earned something, the ones to pay first."""

        with self._uow() as uow:
            rows = []
            for seller in uow.sellers.all():
                owed = balances(uow, seller.id)
                if owed:
                    view = {
                        "seller_id": seller.id,
                        "display_name": seller.display_name,
                        "email": seller.user.email,
                        "is_active": seller.is_active,
                        **account_view(uow, seller.id),
                    }
                    rows.append((max(each.left for each in owed.values()), view))
            rows.sort(key=lambda row: row[0], reverse=True)
            return {"items": [view for _, view in rows]}

    def record(self, seller_id: int, data: PayoutInput, actor_id: int) -> int:
        with self._uow() as uow:
            # Locked: the same payment sent twice must find the balance already lowered.
            if uow.lock(Seller, seller_id) is None:
                raise NotFoundError("Seller", str(seller_id))
            owed = balances(uow, seller_id).get(data.currency, Balance())
            if data.amount > owed.left:
                raise ApplicationError(
                    "payout_too_large", "This is more than the seller is owed.", status_code=409
                )
            payout = SellerPayout(
                seller_id=seller_id, recorded_by_user_id=actor_id, **data.model_dump()
            )
            uow.add(payout)
            uow.flush()
            audit.record(
                uow,
                actor_id,
                "payout.recorded",
                "seller_payout",
                payout.id,
                seller_id=seller_id,
                amount=str(data.amount),
                currency=data.currency,
            )
            return payout.id

    def remove(self, payout_id: int, actor_id: int) -> None:
        """For a typing mistake; the audit log keeps it."""

        with self._uow() as uow:
            payout = uow.get(SellerPayout, payout_id)
            if payout is None:
                raise NotFoundError("Payout", str(payout_id))
            audit.record(
                uow,
                actor_id,
                "payout.removed",
                "seller_payout",
                payout_id,
                seller_id=payout.seller_id,
                amount=str(payout.amount),
                currency=payout.currency,
            )
            uow.delete(payout)
