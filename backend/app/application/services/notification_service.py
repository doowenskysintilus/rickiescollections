"""E-mails about orders, parcels, accounts and seller gifts, sent from the notifications
table (an outbox).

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
REWARD, RISK = "seller.reward", "seller.risk"
ORDER, TODO = "order.paid", "admin.todo"
# How long each e-mail is worth sending: a week-old "your parcel left" is noise (e.g. when SMTP
# is configured long after launch), and an account link is useless once it has expired.
LINK_LIFETIME = {RESET: timedelta(hours=1), VERIFY: timedelta(days=2)}
STALE_AFTER = {
    SHIPPED: timedelta(days=7),
    DELIVERED: timedelta(days=7),
    REWARD: timedelta(days=30),
    RISK: timedelta(days=14),
    ORDER: timedelta(days=7),
    TODO: timedelta(days=2),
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
        if notification.kind == RISK:
            return self._risk(user, notification)
        if notification.kind == ORDER:
            return self._order(user, notification)
        if notification.kind == TODO:
            return self._todo(notification)
        return self._parcel(user, notification)

    def _order(self, user: User, notification: Notification) -> tuple[str, str]:
        order = notification.payload
        number, currency = str(order["number"]), str(order["currency"])
        lines, address = order["lines"], order["address"]
        assert isinstance(lines, list) and isinstance(address, dict)
        name = user.customer.first_name if user.customer else ""

        def details(french: bool) -> list[str]:
            def amount(value: object) -> str:
                return f"{str(value).replace('.', ',') if french else value} {currency}"

            labels = (
                ("Emballage", "Livraison", "Taxes", "Total payé", "Livré à")
                if french
                else ("Packaging", "Shipping", "Taxes", "Total paid", "Shipping to")
            )
            colon = " :" if french else ":"
            extras = zip(
                labels, (order["packaging"], order["shipping"], order["tax"]), strict=False
            )
            return [
                *(
                    f"{quantity} x {title}{colon} {amount(price)}"
                    for quantity, title, price in lines
                ),
                *(f"{label}{colon} {amount(cost)}" for label, cost in extras if float(str(cost))),
                f"{labels[3]}{colon} {amount(order['paid'])}",
                "",
                f"{labels[4]}{colon}",
                str(address.get("name", "")),
                ", ".join(str(address[k]) for k in ("line1", "line2") if address.get(k)),
                " ".join(
                    str(address.get(k, "")) for k in ("city", "region", "postal_code", "country")
                ),
            ]

        page = f"{self._site_url}/compte/commandes/{quote(number)}"
        page_en = f"{self._site_url}/en/compte/commandes/{quote(number)}"
        follow, follow_en = ["Suivre votre commande :", page], ["Follow your order:", page_en]
        if not user.password_hash:
            follow = [
                "Pour suivre cette commande ou demander un retour, choisissez d'abord un mot de",
                f"passe avec cette adresse : {self._site_url}/mot-de-passe/oublie",
            ]
            follow_en = [
                "To follow this order or ask for a return, first choose a password with this",
                f"address: {self._site_url}/en/mot-de-passe/oublie",
            ]
        body = [
            f"Bonjour {name},".replace(" ,", ","),
            "",
            f"Merci ! Votre paiement est reçu et nous préparons votre commande {number}.",
            "",
            *details(french=True),
            "",
            *follow,
            "Vous recevrez un courriel au départ de chaque colis.",
            "",
            "-----",
            "",
            f"Hello {name},".replace(" ,", ","),
            "",
            f"Thank you! We received your payment and are preparing your order {number}.",
            "",
            *details(french=False),
            "",
            *follow_en,
            "You will get an e-mail when each parcel leaves.",
            "",
            "Rickie Collection",
        ]
        return f"Commande confirmée / Order confirmed ({number})", "\n".join(body)

    def _todo(self, notification: Notification) -> tuple[str, str]:
        """For the team: French only, like the back office."""

        items = notification.payload["items"]
        assert isinstance(items, list)
        total = sum(int(item["count"]) for item in items)
        lines = [
            "Bonjour,",
            "",
            "Voici ce qui vous attend dans l'administration :",
            "",
            *(f"- {i['count']} {i['label']} : {self._site_url}{i['page']}" for i in items),
            "",
            "Ce message revient chaque matin tant qu'il reste quelque chose à traiter.",
        ]
        return f"À traiter : {total} point{'s' if total > 1 else ''}", "\n".join(lines)

    def _reward(self, user: User, notification: Notification) -> tuple[str, str]:
        reward = notification.payload
        start = str(reward["start"])
        year, quarter = start[:4], (int(start[5:7]) + 2) // 3
        cash, articles = str(reward["cash"]), str(reward["articles"]).removesuffix(".00")
        name = user.customer.first_name if user.customer else ""
        lines = [
            f"Bonjour {name},".replace(" ,", ","),
            "",
            f"Bravo ! Vos résultats du trimestre {quarter} de {year} sont de la classe "
            f"{reward['class_name']}.",
            f"Votre cadeau, au choix : {cash.replace('.', ',')} $ ajoutés à vos gains, ou des "
            f"articles de la boutique pour {articles} $ (dollars canadiens).",
            f"Choisissez avant le {reward['choose_by']} dans votre espace vendeur. Sans réponse, "
            "le montant est ajouté à vos gains :",
            f"{self._site_url}/vendeur",
            "",
            "-----",
            "",
            f"Hello {name},".replace(" ,", ","),
            "",
            f"Well done! Your results for Q{quarter} {year} are in the "
            f"{reward['class_name_en']} class.",
            f"Your gift, as you prefer: ${cash} added to your earnings, or articles from the "
            f"shop worth ${articles} (Canadian dollars).",
            f"Choose by {reward['choose_by']} in your seller space. Without an answer, the amount "
            "is added to your earnings:",
            f"{self._site_url}/en/vendeur",
            "",
            "Rickie Collection",
        ]
        return "Votre cadeau du trimestre / Your quarterly gift", "\n".join(lines)

    def _risk(self, user: User, notification: Notification) -> tuple[str, str]:
        news = notification.payload
        orders, revenue = int(str(news["orders_left"])), str(news["revenue_left"])
        fr, en = [], []
        if orders:
            fr.append(f"{orders} commande{'s' if orders > 1 else ''}")
            en.append(f"{orders} more order{'s' if orders > 1 else ''}")
        if float(revenue) > 0:
            fr.append(f"{revenue.replace('.', ',')} $ de ventes")
            en.append(f"${revenue} more in sales")
        name = user.customer.first_name if user.customer else ""
        lines = [
            f"Bonjour {name},".replace(" ,", ","),
            "",
            f"Pour rester dans la classe {news['class_name']}, il vous manque "
            f"{' et '.join(fr)} avant le {news['end']} (dollars canadiens).",
            f"Sinon, vous passerez dans la classe {news['below']}. Vous pourrez remonter dès que "
            "vos ventes le permettront.",
            "Votre espace vendeur :",
            f"{self._site_url}/vendeur",
            "",
            "-----",
            "",
            f"Hello {name},".replace(" ,", ","),
            "",
            f"To stay in the {news['class_name_en']} class, you need {' and '.join(en)} "
            f"by {news['end']} (Canadian dollars).",
            f"Otherwise you will move to the {news['below_en']} class. You can move back up as "
            "soon as your sales allow it.",
            "Your seller space:",
            f"{self._site_url}/en/vendeur",
            "",
            "Rickie Collection",
        ]
        return "Gardez votre classe de vendeur / Keep your seller class", "\n".join(lines)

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
