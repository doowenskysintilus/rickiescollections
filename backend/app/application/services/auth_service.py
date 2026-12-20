"""Registration, sign-in (lockout, authenticator codes), e-mailed account links, token revocation
and RBAC lookups."""

import hashlib
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Protocol

from werkzeug.security import check_password_hash, generate_password_hash

from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.notification_service import LINK_LIFETIME, RESET, VERIFY
from app.application.services.seller_service import EARNED
from app.core.exceptions.errors import ApplicationError
from app.domain.services import totp
from app.domain.value_objects.statuses import OrderStatus, ReturnStatus
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.catalog import Favorite, ProductReview
from app.infrastructure.persistence.models.commerce import Cart, Order
from app.infrastructure.persistence.models.fulfillment import ReturnRequest
from app.infrastructure.persistence.models.identity import AccountToken, Customer, User
from app.infrastructure.persistence.models.system import Notification
from app.infrastructure.vision.barcode import qr_data_uri

# Compared against when the account does not exist, to keep response timing similar.
_DUMMY_HASH = generate_password_hash("not-a-real-password")

MAX_FAILURES = 10  # wrong passwords or codes in a row
LOCK_FOR = timedelta(minutes=15)
ISSUER = "Rickie Collection"  # the name authenticator apps show
# Nothing left to deliver, collect or decide.
SETTLED = (OrderStatus.DELIVERED, OrderStatus.CANCELLED, OrderStatus.REFUNDED)
PURPOSES = {RESET: "reset", VERIFY: "verify"}


class Cipher(Protocol):
    def encrypt(self, plaintext: str) -> bytes: ...
    def decrypt(self, ciphertext: bytes) -> str: ...


class Mailer(Protocol):
    def send_now(self, notification_id: int) -> None: ...


@dataclass(frozen=True, slots=True)
class Identity:
    user_id: int
    email: str
    roles: tuple[str, ...]
    permissions: frozenset[str]
    auth_version: int
    email_verified: bool = False
    mfa_enabled: bool = False
    # A staff account (any permission) while authenticator codes are mandatory for staff.
    mfa_required: bool = False
    guest: bool = False  # no password yet


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _error(code: str, message: str, status: int = 400) -> ApplicationError:
    return ApplicationError(code, message, status_code=status)


INVALID_LINK = ("invalid_token", "This link is invalid or has expired. Ask for a new one.")


class AuthService:
    def __init__(
        self,
        uow_factory: UnitOfWorkFactory,
        cipher: Cipher,
        mailer: Mailer,
        mfa_enforced: bool = False,
    ) -> None:
        self._uow = uow_factory
        self._cipher = cipher
        self._mailer = mailer
        self._mfa_enforced = mfa_enforced

    def _identity(self, user: User) -> Identity:
        permissions = frozenset(p.code for role in user.roles for p in role.permissions)
        return Identity(
            user_id=user.id,
            email=user.email,
            auth_version=user.auth_version,
            roles=tuple(role.name for role in user.roles),
            permissions=permissions,
            email_verified=user.email_verified_at is not None,
            mfa_enabled=user.totp_enabled_at is not None,
            mfa_required=self._mfa_enforced and bool(permissions),
            guest=not user.password_hash,
        )

    def register_customer(
        self, email: str, password: str, first_name: str, last_name: str
    ) -> Identity:
        email = email.lower()
        with self._uow() as uow:
            if uow.users.by_email(email):
                raise _error("email_taken", "This email is already registered.", 409)
            user = User(email=email, password_hash=generate_password_hash(password))
            user.customer = Customer(first_name=first_name, last_name=last_name)
            uow.add(user)
            uow.flush()
            mail = self._link(uow, user, VERIFY)
            identity = self._identity(user)
        self._mailer.send_now(mail)
        return identity

    def open_guest(self, email: str, current_id: int | None = None) -> Identity:
        """To buy without choosing a password. An address is not proof of who types it: once it
        has a password, an order or anything saved, only the e-mailed link opens it.
        `current_id`: a guest who mistyped the address corrects it and keeps the cart."""

        email = email.lower()
        with self._uow() as uow:
            user = uow.users.by_email(email)
            current = uow.users.get(current_id) if current_id is not None else None
            if current and current.is_active and not current.password_hash:
                if current is user:
                    return self._identity(user)
                if user is None and not self._has_bought(uow, current):
                    current.email = email
                    return self._identity(current)
            if user is None:
                user = User(email=email, password_hash="")
                user.customer = Customer(first_name="", last_name="")
                uow.add(user)
                uow.flush()
            elif not self._untouched(uow, user):
                raise _error("guest_known", "This address was already used here.", 409)
            else:
                user.auth_version += 1  # whoever typed this address before is out
            return self._identity(user)

    @staticmethod
    def _has_bought(uow: UnitOfWork, user: User) -> bool:
        unpaid = (OrderStatus.PENDING_PAYMENT, OrderStatus.CANCELLED)
        orders = uow.find(Order, customer_id=user.customer.id) if user.customer else []
        return any(order.status not in unpaid for order in orders)

    @staticmethod
    def _untouched(uow: UnitOfWork, user: User) -> bool:
        customer = user.customer
        return (
            user.is_active
            and not user.password_hash
            and user.totp_secret is None
            and customer is not None
            and not customer.first_name
            and not customer.phone
            and not customer.addresses
            and not uow.find(Order, customer_id=customer.id)
            and uow.sellers.by_user(user.id) is None
        )

    def authenticate(self, email: str, password: str, code: str | None = None) -> Identity:
        """With an authenticator enabled, the code is asked for once the password is right."""

        error: ApplicationError | None = None
        with self._uow() as uow:
            user = uow.users.by_email(email.lower())
            now = utcnow()
            if user and user.locked_until and user.locked_until > now:
                error = _error(
                    "account_locked",
                    "Too many failed attempts. Try again in 15 minutes, or reset your password.",
                    429,
                )
            elif not (
                check_password_hash((user.password_hash if user else "") or _DUMMY_HASH, password)
                and user
                and user.password_hash
                and user.is_active
            ):
                if user and user.is_active:
                    self._failure(uow, user, now)
                error = _error("invalid_credentials", "Invalid email or password.", 401)
            elif user.totp_enabled_at and not code:
                error = _error(
                    "mfa_code_required", "Enter the code from your authenticator app.", 401
                )
            elif user.totp_enabled_at:
                step = self._step(user, code or "")
                if step is None:
                    self._failure(uow, user, now)
                    error = _error("invalid_code", "This code is not valid. Try the next one.", 401)
                else:
                    user.totp_last_step = step
            if error is None and user is not None:
                user.failed_logins, user.locked_until = 0, None
                user.last_login_at = now
                audit.record(uow, user.id, "auth.login", "user", user.id)
                identity = self._identity(user)
        if error is not None:
            raise error  # after the commit: the failed attempt stays counted
        return identity

    def _failure(self, uow: UnitOfWork, user: User, now: datetime) -> None:
        user.failed_logins += 1
        if user.failed_logins >= MAX_FAILURES:
            user.failed_logins, user.locked_until = 0, now + LOCK_FOR
            audit.record(uow, None, "auth.locked", "user", user.id)

    def _step(self, user: User, code: str) -> int | None:
        if user.totp_secret is None:
            return None
        secret = self._cipher.decrypt(user.totp_secret)
        return totp.matching_step(secret, code, time.time(), user.totp_last_step)

    def identity(self, user_id: int) -> Identity | None:
        with self._uow() as uow:
            user = uow.users.get(user_id)
            return self._identity(user) if user and user.is_active else None

    # Authenticator codes ----------------------------------------------------------------------

    def start_mfa(self, user_id: int) -> dict[str, str]:
        """A new secret, kept until the first code confirms the app holds it."""

        with self._uow() as uow:
            user = self._active(uow, user_id)
            if user.totp_enabled_at:
                raise _error("mfa_enabled", "Two-step sign-in is already on.", 409)
            secret = totp.new_secret()
            user.totp_secret, user.totp_last_step = self._cipher.encrypt(secret), None
            uri = totp.otpauth_uri(secret, user.email, ISSUER)
            return {"secret": secret, "uri": uri, "qr": qr_data_uri(uri)}

    def enable_mfa(self, user_id: int, code: str) -> None:
        """Ends every session: the next sign-in asks for a code."""

        with self._uow() as uow:
            user = self._active(uow, user_id)
            if user.totp_enabled_at:
                raise _error("mfa_enabled", "Two-step sign-in is already on.", 409)
            step = self._step(user, code)
            if step is None:
                raise _error("invalid_code", "This code is not valid. Try the next one.")
            user.totp_enabled_at, user.totp_last_step = utcnow(), step
            user.auth_version += 1
            audit.record(uow, user.id, "auth.mfa_enabled", "user", user.id)

    def disable_mfa(self, user_id: int, password: str, code: str) -> None:
        with self._uow() as uow:
            user = self._active(uow, user_id)
            if not user.totp_enabled_at:
                raise _error("mfa_disabled", "Two-step sign-in is already off.", 409)
            if self._identity(user).mfa_required:
                raise _error("mfa_staff", "Staff accounts must keep two-step sign-in.", 409)
            if not check_password_hash(user.password_hash, password):
                raise _error("invalid_credentials", "The password is not correct.")
            if self._step(user, code) is None:
                raise _error("invalid_code", "This code is not valid. Try the next one.")
            user.totp_secret = user.totp_enabled_at = user.totp_last_step = None
            user.auth_version += 1
            audit.record(uow, user.id, "auth.mfa_disabled", "user", user.id)

    # Closing the account ----------------------------------------------------------------------

    def delete_account(self, user_id: int, password: str, code: str) -> None:
        """Erases the person. Their orders stay, with the address shipped to: the law asks shops to
        keep them."""

        with self._uow() as uow:
            user = self._active(uow, user_id)
            if not check_password_hash(user.password_hash, password):
                raise _error("wrong_password", "The password is incorrect.", 403)
            if user.totp_enabled_at and self._step(user, code) is None:
                raise _error("invalid_code", "This code is not valid. Try the next one.")
            if user.roles:
                raise _error("account_staff", "A team account is closed by an administrator.", 409)
            customer = user.customer
            orders = uow.find(Order, customer_id=customer.id) if customer else []
            if any(o.status not in SETTLED for o in orders) or any(
                uow.find(ReturnRequest, order_item_id=item.id, status=ReturnStatus.REQUESTED)
                for o in orders
                for item in o.items
            ):
                raise _error("account_in_use", "An order or a return is still under way.", 409)
            seller = uow.sellers.by_user(user_id)
            if seller:
                if any(o.status in EARNED for o in uow.find(Order, seller_id=seller.id)):
                    raise _error("account_seller", "Commissions must be settled first.", 409)
                uow.delete(seller)
            for owned in (Favorite, ProductReview, Notification, AccountToken):
                for row in uow.find(owned, user_id=user_id):
                    uow.delete(row)
            if customer:
                for cart in uow.find(Cart, customer_id=customer.id):
                    uow.delete(cart)
                customer.addresses = []
                customer.first_name = customer.last_name = ""
                customer.phone = None
            user.email = f"deleted-{user_id}@account.invalid"
            user.password_hash = generate_password_hash(secrets.token_urlsafe(32))
            user.totp_secret = user.totp_enabled_at = user.totp_last_step = None
            user.is_active, user.deleted_at = False, utcnow()
            user.auth_version += 1
            audit.record(uow, None, "account.deleted", "user", user_id)

    # E-mailed links ---------------------------------------------------------------------------

    def request_password_reset(self, email: str) -> None:
        """Answers the same whether or not the address has an account."""

        mail = None
        with self._uow() as uow:
            user = uow.users.by_email(email.lower())
            if user and user.is_active:
                mail = self._link(uow, user, RESET)
        if mail is not None:
            self._mailer.send_now(mail)

    def reset_password(self, token: str, new_password: str) -> None:
        """Ends every session and unlocks the account; the link also proves the address."""

        with self._uow() as uow:
            user = self._use_link(uow, token, RESET)
            user.password_hash = generate_password_hash(new_password)
            user.auth_version += 1
            user.failed_logins, user.locked_until = 0, None
            user.email_verified_at = user.email_verified_at or utcnow()
            audit.record(uow, user.id, "auth.password_reset", "user", user.id)

    def verify_email(self, token: str) -> None:
        with self._uow() as uow:
            user = self._use_link(uow, token, VERIFY)
            user.email_verified_at = user.email_verified_at or utcnow()

    def resend_verification(self, user_id: int) -> None:
        mail = None
        with self._uow() as uow:
            user = self._active(uow, user_id)
            if user.email_verified_at is None:
                mail = self._link(uow, user, VERIFY)
        if mail is not None:
            self._mailer.send_now(mail)

    def _link(self, uow: UnitOfWork, user: User, kind: str) -> int:
        """Queues the e-mail; earlier links of the same kind stop working."""

        now = utcnow()
        for old in uow.find(AccountToken, user_id=user.id, purpose=PURPOSES[kind], used_at=None):
            old.used_at = now
        token = secrets.token_urlsafe(32)
        digest = _hash(token)
        uow.add(
            AccountToken(
                user_id=user.id,
                purpose=PURPOSES[kind],
                token_hash=digest,
                expires_at=now + LINK_LIFETIME[kind],
            )
        )
        mail = Notification(
            user_id=user.id, kind=kind, payload={"token": token}, dedupe_key=f"{kind}:{digest}"
        )
        uow.add(mail)
        uow.flush()
        return mail.id

    def _use_link(self, uow: UnitOfWork, token: str, kind: str) -> User:
        found = uow.find(AccountToken, token_hash=_hash(token), purpose=PURPOSES[kind])
        link = found[0] if found else None
        if link is None or link.used_at is not None or link.expires_at <= utcnow():
            raise _error(*INVALID_LINK)
        user = uow.get(User, link.user_id)
        if user is None or not user.is_active or user.deleted_at is not None:
            raise _error(*INVALID_LINK)
        link.used_at = utcnow()
        return user

    def _active(self, uow: UnitOfWork, user_id: int) -> User:
        user = uow.users.get(user_id)
        if user is None or not user.is_active:
            raise _error("not_found", "This account is no longer active.", 404)
        return user

    # Tokens -----------------------------------------------------------------------------------

    def is_token_rejected(self, jti: str, user_id: int, auth_version: int) -> bool:
        """Revoked, account disabled, or issued before a password change."""

        with self._uow() as uow:
            if uow.users.is_token_revoked(jti):
                return True
            user = uow.users.get(user_id)
            return not user or not user.is_active or user.auth_version != auth_version

    def revoke_token(self, jti: str, user_id: int, expires_at: datetime) -> None:
        with self._uow() as uow:
            if not uow.users.is_token_revoked(jti):
                uow.users.revoke_token(jti, user_id, expires_at)

    def purge_expired(self) -> int:
        """Deny-list entries and account links past their expiry: they can no longer be used."""

        with self._uow() as uow:
            return uow.users.purge_expired(utcnow())
