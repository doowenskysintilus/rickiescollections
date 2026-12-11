"""Registration, credential verification, token revocation and RBAC lookups."""

from dataclasses import dataclass
from datetime import datetime

from werkzeug.security import check_password_hash, generate_password_hash

from app.application.interfaces.unit_of_work import UnitOfWorkFactory
from app.application.services import audit
from app.core.exceptions.errors import ApplicationError
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.identity import Customer, User

# Compared against when the account does not exist, to keep response timing similar.
_DUMMY_HASH = generate_password_hash("not-a-real-password")


@dataclass(frozen=True, slots=True)
class Identity:
    user_id: int
    email: str
    roles: tuple[str, ...]
    permissions: frozenset[str]
    auth_version: int


def _identity(user: User) -> Identity:
    return Identity(
        user_id=user.id,
        email=user.email,
        auth_version=user.auth_version,
        roles=tuple(role.name for role in user.roles),
        permissions=frozenset(p.code for role in user.roles for p in role.permissions),
    )


class AuthService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    def register_customer(
        self, email: str, password: str, first_name: str, last_name: str
    ) -> Identity:
        email = email.lower()
        with self._uow() as uow:
            if uow.users.by_email(email):
                raise ApplicationError(
                    "email_taken", "This email is already registered.", status_code=409
                )
            user = User(email=email, password_hash=generate_password_hash(password))
            user.customer = Customer(first_name=first_name, last_name=last_name)
            uow.add(user)
            uow.flush()
            return _identity(user)

    def authenticate(self, email: str, password: str) -> Identity:
        with self._uow() as uow:
            user = uow.users.by_email(email.lower())
            stored_hash = user.password_hash if user else _DUMMY_HASH
            valid = check_password_hash(stored_hash, password)
            if not (user and valid and user.is_active):
                raise ApplicationError(
                    "invalid_credentials", "Invalid email or password.", status_code=401
                )
            user.last_login_at = utcnow()
            audit.record(uow, user.id, "auth.login", "user", user.id)
            return _identity(user)

    def identity(self, user_id: int) -> Identity | None:
        with self._uow() as uow:
            user = uow.users.get(user_id)
            return _identity(user) if user and user.is_active else None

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
