"""Audit trail written in the same transaction as the change it describes."""

from app.application.interfaces.unit_of_work import UnitOfWork
from app.infrastructure.persistence.models.system import AuditLog


def record(
    uow: UnitOfWork,
    actor_id: int | None,
    action: str,
    entity_type: str,
    entity_id: int | None,
    **details: object,
) -> None:
    uow.add(
        AuditLog(
            actor_user_id=actor_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            details=details,
        )
    )
