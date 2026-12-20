"""E-mails about parcels, accounts and seller gifts, sent from the notifications table (an outbox).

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
RESET, VERIFY = "account.reset", "account.verify"
REWARD = "seller.reward"
# How long each e-mail is worth sending: a week-old "your parcel left" is noise (e.g. when SMTP
# is configured long after launch), and an account link is useless once it has expired.
LINK_LIFETIME = {RESET: timedelta(hours=1), VERIFY: timedelta(days=2)}
STALE_AFTER = {
    SHIPPED: timedelta(days=7),
    DELIVERED: timedelta(days=7),
    REWARD: timedelta(days=30),
    **LINK_LIFETIME,
}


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
            ids = [n.id for n in uow.find(Notification, sent_at=None) if n.kind in STALE_AFTER]
        sent = 0
        for notification_id in ids[:limit]:
            outcome = self._deliver(notification_id)
            if outcome is None:
                return sent  # the server is down: the rest waits for the next run
            sent += outcome
        return sent

    def send_now(self, notification_id: int) -> None:
        """For an account link: the person is waiting for it. Left queued when it fails."""

        if self._send is not None:
            self._deliver(notification_id)

    def _deliver(self, notification_id: int) -> int | None:
        """1 sent, 0 skipped, None when the mail server failed."""

        assert self._send is not None
        with self._uow() as uow:
            notification = uow.lock(Notification, notification_id)
            if notification is None or notification.sent_at is not None:
                return 0
            user = uow.get(User, notification.user_id) if notification.user_id else None
            fresh = notification.created_at > utcnow() - STALE_AFTER[notification.kind]
            result = 0
            if fresh and user and user.is_active and user.deleted_at is None:
                try:
                    self._send(user.email, *self._compose(user, notification))
                except Exception as exc:
                    error = type(exc).__name__  # never the message: it may hold the address
                    logger.warning("e-mail %s not sent: %s", notification_id, error)
                    return None
                result = 1
            # Marked even when skipped (account gone, news too old), so it is never retried.
            notification.sent_at = utcnow()
            if notification.kind in LINK_LIFETIME:
                notification.payload = {}  # the link now lives only in the e-mail
            return result

    def _compose(self, user: User, notification: Notification) -> tuple[str, str]:
        if notification.kind in LINK_LIFETIME:
            return self._account_link(user, notification)
        if notification.kind == REWARD:
            return self._reward(user, notification)
        return self._parcel(user, notification)

    def _reward(self, user: User, notification: Notification) -> tuple[str, str]:
        reward = notification.payload
        place, start = int(str(reward["place"])), str(reward["start"])
        year, quarter = start[:4], (int(start[5:7]) + 2) // 3
        revenue = reward["basis"] == "REVENUE"
        name = user.customer.first_name if user.customer else ""
        lines = [
            f"Bonjour {name},".replace(" ,", ","),
            "",
            f"Bravo ! Vous êtes {place}{'re' if place == 1 else 'e'} au classement des vendeurs "
            f"par {"chiffre d'affaires" if revenue else 'nombre de ventes'} "
            f"(trimestre {quarter} de {year}).",
            f"Votre cadeau : {reward['gift']}",
            "Nous vous écrirons pour convenir de la remise. Votre espace vendeur :",
            f"{self._site_url}/vendeur",
            "",
            "-----",
            "",
            f"Hello {name},".replace(" ,", ","),
            "",
            f"Well done! You are number {place} in the sellers' ranking "
            f"by {'revenue' if revenue else 'number of sales'} (Q{quarter} {year}).",
            f"Your gift: {reward['gift_en']}",
            "We will write to you to arrange the handover. Your seller space:",
            f"{self._site_url}/en/vendeur",
            "",
            "Rickie Collection",
        ]
        return "Vous avez gagné un cadeau / You won a gift", "\n".join(lines)

    def _account_link(self, user: User, notification: Notification) -> tuple[str, str]:
        token = quote(str(notification.payload["token"]))
        name = user.customer.first_name if user.customer else ""
        if notification.kind == RESET:
            subject = "Réinitialiser votre mot de passe / Reset your password"
            link = f"{self._site_url}/mot-de-passe/nouveau?jeton={token}"
            fr = (
                "Pour choisir un nouveau mot de passe, ouvrez ce lien (valable une heure) :",
                "Si vous n'avez rien demandé, ignorez ce message : le mot de passe reste le même.",
            )
            en = (
                "To choose a new password, open this link (valid for one hour):",
                "If you did not ask for it, ignore this message: your password stays the same.",
            )
        else:
            subject = "Confirmez votre adresse / Confirm your e-mail address"
            link = f"{self._site_url}/compte/confirmer?jeton={token}"
            fr = (
                "Pour confirmer votre adresse, ouvrez ce lien (valable deux jours) :",
                "Si vous n'avez pas créé de compte, ignorez ce message.",
            )
            en = (
                "To confirm your address, open this link (valid for two days):",
                "If you did not create an account, ignore this message.",
            )
        lines = [
            f"Bonjour {name},".replace(" ,", ","),
            "",
            fr[0],
            link,
            "",
            fr[1],
            "",
            "-----",
            "",
            f"Hello {name},".replace(" ,", ","),
            "",
            en[0],
            link,
            "",
            en[1],
            "",
            "Rickie Collection",
        ]
        return subject, "\n".join(lines)

    def _parcel(self, user: User, notification: Notification) -> tuple[str, str]:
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
