"""Back-office management of accounts and roles."""

from app.application.dto.commerce import UserQuery, UserUpdate
from app.application.interfaces.unit_of_work import UnitOfWorkFactory
from app.application.services import audit
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.infrastructure.persistence.models.identity import User


class UserAdminService:
    def __init__(self, uow_factory: UnitOfWorkFactory) -> None:
        self._uow = uow_factory

    def list_users(self, query: UserQuery) -> dict[str, object]:
        with self._uow() as uow:
            users, total = uow.users.search(query.q, query.page, query.page_size)
            return {
                "items": [self._view(user) for user in users],
                "total": total,
                "roles": [role.name for role in uow.users.roles()],
            }

    def update(self, user_id: int, data: UserUpdate, actor_id: int) -> dict[str, object]:
        with self._uow() as uow:
            user = uow.users.get(user_id)
            if not user:
                raise NotFoundError("User", str(user_id))
            removes_admin = data.roles is not None and "admin" not in data.roles
            if user_id == actor_id and (data.is_active is False or removes_admin):
                raise ApplicationError(
                    "self_lockout",
                    "You cannot deactivate yourself or remove your own administrator role.",
                    status_code=409,
                )
            if data.roles is not None:
                known = {role.name: role for role in uow.users.roles()}
                unknown = sorted(set(data.roles) - set(known))
                if unknown:
                    raise ApplicationError(
                        "unknown_role", f"Unknown role: {', '.join(unknown)}", status_code=422
                    )
                user.roles = [known[name] for name in dict.fromkeys(data.roles)]
            if data.is_active is not None:
                user.is_active = data.is_active
            audit.record(
                uow, actor_id, "user.updated", "user", user_id, **data.model_dump(exclude_none=True)
            )
            return self._view(user)

    @staticmethod
    def _view(user: User) -> dict[str, object]:
        customer = user.customer
        return {
            "id": user.id,
            "email": user.email,
            "name": f"{customer.first_name} {customer.last_name}" if customer else "",
            "is_active": user.is_active,
            "roles": sorted(role.name for role in user.roles),
            "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None,
        }
