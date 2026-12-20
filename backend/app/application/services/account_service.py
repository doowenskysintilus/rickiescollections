"""A customer's own profile, addresses and password."""

from collections.abc import Iterable

from werkzeug.security import check_password_hash, generate_password_hash

from app.application.dto.commerce import AddressInput, PasswordChange, ProfileUpdate
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.identity import (
    AccountToken,
    Address,
    Customer,
    User,
)

MAX_ADDRESSES = 10


def remember_address(customer: Customer, data: AddressInput) -> None:
    """The address comes first from now on; one already saved is not added twice."""

    fields = {
        "recipient_name": data.name,
        "line1": data.line1,
        "line2": data.line2 or None,
        "city": data.city,
        "region": data.region,
        "postal_code": data.postal_code,
        "country_code": data.country,
    }

    def folded(values: Iterable[object]) -> list[str]:
        return [str(v or "").casefold() for v in values]

    known = next(
        (
            a
            for a in customer.addresses
            if folded(getattr(a, f) for f in fields) == folded(fields.values())
        ),
        None,
    )
    if known is None:
        known = Address(**fields)
        oldest_first = sorted(customer.addresses, key=lambda a: a.updated_at)
        for old in oldest_first[: max(0, len(customer.addresses) + 1 - MAX_ADDRESSES)]:
            customer.addresses.remove(old)
        customer.addresses.append(known)
    known.phone = data.phone or None
    known.updated_at = utcnow()


class AccountService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    def profile(self, user_id: int) -> dict[str, object]:
        with self._uow() as uow:
            return self._view(self._customer(self._user(uow, user_id)))

    def update_profile(self, user_id: int, data: ProfileUpdate) -> dict[str, object]:
        with self._uow() as uow:
            customer = self._customer(self._user(uow, user_id))
            for field, value in data.model_dump().items():
                setattr(customer, field, value)
            return self._view(customer)

    def addresses(self, user_id: int) -> list[dict[str, object]]:
        """The last one used first."""

        with self._uow() as uow:
            customer = self._user(uow, user_id).customer
            return [
                {
                    "id": a.id,
                    "name": a.recipient_name,
                    "line1": a.line1,
                    "line2": a.line2 or "",
                    "city": a.city,
                    "region": a.region,
                    "postal_code": a.postal_code,
                    "country": a.country_code,
                    "phone": a.phone or "",
                }
                for a in sorted(
                    customer.addresses if customer else [],
                    key=lambda a: (a.updated_at, a.id),
                    reverse=True,
                )
            ]

    def add_address(self, user_id: int, data: AddressInput) -> None:
        with self._uow() as uow:
            remember_address(self._customer(self._user(uow, user_id)), data)

    def remove_address(self, user_id: int, address_id: int) -> None:
        with self._uow() as uow:
            customer = self._customer(self._user(uow, user_id))
            for address in [a for a in customer.addresses if a.id == address_id]:
                customer.addresses.remove(address)

    def change_password(self, user_id: int, data: PasswordChange) -> None:
        """Bumping auth_version signs out every existing session."""

        with self._uow() as uow:
            user = self._user(uow, user_id)
            if not check_password_hash(
                user.password_hash, data.current_password.get_secret_value()
            ):
                raise ApplicationError(
                    "wrong_password", "The current password is incorrect.", status_code=403
                )
            user.password_hash = generate_password_hash(data.new_password.get_secret_value())
            user.auth_version += 1
            # A reset link asked for before the change must not undo it.
            for link in uow.find(AccountToken, user_id=user_id, purpose="reset", used_at=None):
                link.used_at = utcnow()
            audit.record(uow, user_id, "auth.password_changed", "user", user_id)

    @staticmethod
    def _user(uow: UnitOfWork, user_id: int) -> User:
        user = uow.users.get(user_id)
        if not user:
            raise NotFoundError("User", str(user_id))
        return user

    @staticmethod
    def _customer(user: User) -> Customer:
        if not user.customer:
            raise NotFoundError("Customer profile", str(user.id))
        return user.customer

    @staticmethod
    def _view(customer: Customer) -> dict[str, object]:
        return {
            "email": customer.user.email,
            "first_name": customer.first_name,
            "last_name": customer.last_name,
            "phone": customer.phone,
            "preferred_currency": customer.preferred_currency or "CAD",
        }
