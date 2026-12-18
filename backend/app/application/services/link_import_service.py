"""Prefills a new product from the page of the product at a supplier or another shop."""

from collections.abc import Callable
from dataclasses import asdict

from app.application.interfaces.unit_of_work import UnitOfWorkFactory
from app.core.exceptions.errors import ApplicationError
from app.domain.services.text_search import fold
from app.infrastructure.web.product_page import PageError, ProductPage


class LinkImportService:
    def __init__(self, uow_factory: UnitOfWorkFactory, read: Callable[[str], ProductPage]) -> None:
        self._uow = uow_factory
        self._read = read

    def preview(self, url: str) -> dict[str, object]:
        """Nothing is saved: the operator checks and corrects the form before creating."""

        try:
            page = self._read(url)
        except PageError as exc:
            raise ApplicationError("link_unreadable", str(exc), status_code=422) from exc
        with self._uow() as uow:
            brand = fold(page.brand)
            match = next(
                (b for b in uow.brands.all_active() if brand and fold(b.name) == brand), None
            )
        return asdict(page) | {"brand_id": match.id if match else None}
