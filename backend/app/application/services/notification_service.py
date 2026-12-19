"""Customer e-mails about their parcels, sent from the notifications table (an outbox).

Fulfillment writes a row in the same transaction as the parcel change, so no e-mail is lost when
the mail server is down; this service sends the waiting rows and marks them sent.
"""

import logging
from collections.abc import Callable
from datetime import timedelta
from urllib.parse import quote

from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.identity import User
from app.infrastructure.persistence.models.system import Notification

logger = logging.getLogger(__name__)

Send = Callable[[str, str, str], None]  # (to, subject, plain-text body)

SHIPPED, DELIVERED = "parcel.shipped", "parcel.delivered"
# A week-old "your parcel left" is noise, e.g. when SMTP is configured long after launch.
STALE_AFTER = timedelta(days=7)


def notify_parcel(uow: UnitOfWork, user_id: int, kind: str, parcel: dict[str, str | None]) -> None:
    """Queues one e-mail per parcel and kind; a second call for the same parcel does nothing."""

    key = f"{kind}:{parcel['shipment_id']}"
    if not uow.find(Notification, dedupe_key=key):
        uow.add(Notification(user_id=user_id, kind=kind, payload=parcel, dedupe_key=key))


class NotificationService:
    def __init__(self, uow_factory: UnitOfWorkFactory, send: Send | None, site_url: str) -> None:
        self._uow = uow_factory
        self._send = send
        self._site_url = site_url.rstrip("/")

    def send_pending(self, limit: int = 50) -> int:
        if self._send is None:
            return 0  # SMTP not configured: the e-mails wait
        with self._uow() as uow:
            ids = [
                n.id for n in uow.find(Notification, sent_at=None) if n.kind in (SHIPPED, DELIVERED)
            ][:limit]
        sent = 0
        for notification_id in ids:
            with self._uow() as uow:
                notification = uow.lock(Notification, notification_id)
                if notification is None or notification.sent_at is not None:
                    continue
                user = uow.get(User, notification.user_id) if notification.user_id else None
                fresh = notification.created_at > utcnow() - STALE_AFTER
                if fresh and user and user.is_active and user.deleted_at is None:
                    try:
                        self._send(user.email, *self._compose(user, notification))
                    except Exception as exc:  # the server is down: retry on the next run
                        error = type(exc).__name__  # never the message: it may hold the address
                        logger.warning("e-mail %s not sent: %s", notification_id, error)
                        return sent
                    sent += 1
                # Marked even when skipped (account gone, news too old), so it is never retried.
                notification.sent_at = utcnow()
        return sent

    def _compose(self, user: User, notification: Notification) -> tuple[str, str]:
        """French first, then English, in the same message: customers in Canada and the
        United States read either."""

        parcel = notification.payload
        number = str(parcel["order_number"])
        name = user.customer.first_name if user.customer else ""
        delivered = notification.kind == DELIVERED
        if delivered:
            subject = f"Votre colis est livré / Your parcel was delivered ({number})"
            news = ("Votre colis a été livré.", "Your parcel was delivered.")
        else:
            subject = f"Votre colis est en route / Your parcel is on its way ({number})"
            news = ("Un colis de votre commande vient de partir.", "A parcel from your order left.")
        url = parcel.get("tracking_url")
        tracking = parcel["tracking_number"]
        follow = (url or f"Numéro de suivi : {tracking}", url or f"Tracking number: {tracking}")
        page = f"{self._site_url}/compte/commandes/{quote(number)}"
        lines = [
            f"Bonjour {name},".replace(" ,", ","),
            "",
            news[0],
            f"Transporteur : {parcel['carrier']}",
            f"Suivre le colis : {follow[0]}",
            "",
            "Le détail de votre commande :",
            page,
            "",
            "-----",
            "",
            f"Hello {name},".replace(" ,", ","),
            "",
            news[1],
            f"Carrier: {parcel['carrier']}",
            f"Track the parcel: {follow[1]}",
            "",
            "Your order details:",
            page,
            "",
            "Rickie Collection",
        ]
        return subject, "\n".join(lines)
