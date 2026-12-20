"""The administrators' morning e-mail: what waits for a person. Nothing waiting, no e-mail."""

from datetime import date, timedelta

from app.application.dto.commerce import RewardQuery
from app.application.interfaces.unit_of_work import UnitOfWorkFactory
from app.application.services.class_service import ClassService
from app.application.services.notification_service import TODO
from app.application.services.order_service import OrderService
from app.application.services.reward_service import RewardService
from app.domain.value_objects.statuses import OrderStatus, SupplierOrderStatus
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.commerce import Order
from app.infrastructure.persistence.models.fulfillment import SupplierOrder
from app.infrastructure.persistence.models.system import Notification

# An order settled outside the site keeps its status: it is not repeated for ever.
RECENT = timedelta(days=14)


class TodoService:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        orders: OrderService,
        classes: ClassService,
        rewards: RewardService,
    ) -> None:
        self._uow = uow_factory
        self._orders = orders
        self._classes = classes
        self._rewards = rewards

    def waiting(self) -> list[dict[str, object]]:
        claims = self._orders.returns()
        sellers = self._classes.sellers()["items"]
        gifts = self._rewards.overview(RewardQuery())
        due = gifts["due"] if gifts["open"] else []
        assert isinstance(sellers, list) and isinstance(due, list)
        since = utcnow() - RECENT
        with self._uow() as uow:
            unsure = [
                o
                for o in uow.find(Order, status=OrderStatus.REQUIRES_ATTENTION)
                if o.updated_at >= since
            ]
            stuck = [
                part
                for status in (SupplierOrderStatus.FAILED, SupplierOrderStatus.UNKNOWN)
                for part in uow.find(SupplierOrder, status=status)
                if part.updated_at >= since
            ]
        counts = [
            (len(unsure), "commande payée à vérifier", "commandes payées à vérifier", "commandes"),
            (
                len(stuck),
                "envoi au fournisseur en échec ou incertain",
                "envois au fournisseur en échec ou incertains",
                "commandes",
            ),
            (
                sum(claim["status"] == "REQUESTED" for claim in claims),
                "demande de retour à décider",
                "demandes de retour à décider",
                "commandes",
            ),
            (
                sum(_refund_missing(claim) for claim in claims),
                "remboursement à relancer",
                "remboursements à relancer",
                "commandes",
            ),
            (
                sum(bool(seller["blocked"]) for seller in sellers),
                "vendeur avec trop de remboursements",
                "vendeurs avec trop de remboursements",
                "vendeurs",
            ),
            (len(due), "cadeau de vendeur à offrir", "cadeaux de vendeurs à offrir", "recompenses"),
        ]
        return [
            {"count": count, "label": one if count == 1 else many, "page": f"/admin/{page}"}
            for count, one, many, page in counts
            if count
        ]

    def remind(self, today: date | None = None) -> int:
        """Queues the e-mail of the day, once per administrator. Returns how many."""

        today = today or utcnow().date()
        items = self.waiting()
        if not items:
            return 0
        queued = 0
        with self._uow() as uow:
            for admin in uow.users.with_role("admin"):
                key = f"{TODO}:{admin.id}:{today.isoformat()}"
                if not uow.find(Notification, dedupe_key=key):
                    payload: dict[str, object] = {"items": items}
                    uow.add(
                        Notification(user_id=admin.id, kind=TODO, payload=payload, dedupe_key=key)
                    )
                    queued += 1
        return queued


def _refund_missing(claim: dict[str, object]) -> bool:
    """Accepted as a refund, but the money did not leave."""

    if claim["status"] != "APPROVED" or claim["resolution"] != "REFUND":
        return False
    refund = claim["refund"]
    return not isinstance(refund, dict) or refund["status"] == "FAILED"
