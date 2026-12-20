"""The shop's return terms by category: the nearest category with terms decides.

These are commercial terms. They never replace the customer's legal rights (a faulty or wrong
item is always handled) and are kept apart from what the supplier accepts.
"""

from datetime import datetime, timedelta

from app.application.interfaces.unit_of_work import UnitOfWork
from app.domain.value_objects.statuses import ReturnReason
from app.infrastructure.persistence.models.catalog import Category
from app.infrastructure.persistence.models.fulfillment import CategoryReturnPolicy

# Reasons that are not a fault: the shop's terms decide whether they are accepted.
NOT_A_FAULT = frozenset(
    {ReturnReason.CHANGE_OF_MIND, ReturnReason.WRONG_SIZE, ReturnReason.WRONG_COLOR}
)


def policy_for(uow: UnitOfWork, category_id: int | None) -> CategoryReturnPolicy | None:
    category = uow.get(Category, category_id) if category_id else None
    while category is not None:
        found = uow.find(CategoryReturnPolicy, category_id=category.id)
        if found:
            return found[0]
        category = uow.get(Category, category.parent_id) if category.parent_id else None
    return None


def policy_view(policy: CategoryReturnPolicy | None) -> dict[str, object] | None:
    if policy is None:
        return None
    return {
        "return_days": policy.return_days,
        "exchange_allowed": policy.exchange_allowed,
        "final_sale": policy.final_sale,
        "conditions": policy.conditions,
        "conditions_en": policy.conditions_en,
    }


def refusal(
    policy: CategoryReturnPolicy | None,
    reason: ReturnReason,
    delivered_at: datetime | None,
    now: datetime,
) -> str | None:
    """Why the shop's terms refuse this request, or None. Faults are never refused here."""

    if policy is None or reason not in NOT_A_FAULT:
        return None
    if policy.final_sale:
        return "final_sale"
    if policy.return_days is None:
        return "no_return_for_reason"
    if delivered_at and now > delivered_at + timedelta(days=policy.return_days):
        return "return_window_over"
    return None
