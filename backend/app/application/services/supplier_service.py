"""Supplier configuration, encrypted credentials and supplier offers."""

from app.application.dto.catalog import OfferInput, SupplierInput, SupplierUpdate
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.publication_service import withdraw_non_compliant
from app.application.services.supplier_access import SupplierAccess, status_of
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.value_objects.statuses import BLOCKED_SUPPLIERS
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.catalog import ProductVariant
from app.infrastructure.persistence.models.suppliers import (
    InventorySnapshot,
    Supplier,
    SupplierCredential,
    SupplierOffer,
    SupplierProduct,
)


class SupplierService:
    def __init__(self, uow_factory: UnitOfWorkFactory, access: SupplierAccess) -> None:
        self._uow = uow_factory
        self._access = access
        self._cipher = access.cipher

    def create(self, data: SupplierInput, actor_id: int) -> int:
        with self._uow() as uow:
            supplier = Supplier(**data.model_dump())
            uow.add(supplier)
            uow.flush()
            audit.record(uow, actor_id, "supplier.created", "supplier", supplier.id)
            return supplier.id

    def list_suppliers(self) -> list[dict[str, object]]:
        with self._uow() as uow:
            credentials = uow.list_all(SupplierCredential)
            return [
                {
                    "id": s.id,
                    "name": s.name,
                    "code": s.code,
                    "adapter_key": s.adapter_key,
                    "is_active": s.is_active,
                    "routing_priority": s.routing_priority,
                    # Names only: credential values never leave the server.
                    "configured_credentials": sorted(
                        c.name for c in credentials if c.supplier_id == s.id
                    ),
                }
                for s in uow.list_all(Supplier)
            ]

    def update(self, supplier_id: int, data: SupplierUpdate, actor_id: int) -> list[int]:
        with self._uow() as uow:
            supplier = self._require(uow, supplier_id)
            changes = data.model_dump(exclude_none=True)
            if data.is_active and (missing := self._access.missing_credentials(uow, supplier)):
                raise ApplicationError(
                    "missing_credentials",
                    f"Set these credentials before enabling: {', '.join(missing)}.",
                    status_code=409,
                )
            if data.is_active and status_of(uow, supplier_id) in BLOCKED_SUPPLIERS:
                raise ApplicationError(
                    "supplier_blocked",
                    "This supplier was set aside: change its verification first.",
                    status_code=409,
                )
            for field, value in changes.items():
                setattr(supplier, field, value)
            audit.record(uow, actor_id, "supplier.updated", "supplier", supplier_id, **changes)
            if data.is_active is False:
                return withdraw_non_compliant(uow, uow.catalog.all_published(), actor_id)
            return []

    def set_credentials(self, supplier_id: int, values: dict[str, str], actor_id: int) -> None:
        with self._uow() as uow:
            # A new key has not been proven to work yet.
            self._require(uow, supplier_id).connection_ok = None
            existing = {
                c.name: c for c in uow.list_all(SupplierCredential) if c.supplier_id == supplier_id
            }
            for name, value in values.items():
                ciphertext = self._cipher.encrypt(value)
                if name in existing:
                    existing[name].ciphertext = ciphertext
                else:
                    uow.add(
                        SupplierCredential(
                            supplier_id=supplier_id, name=name, ciphertext=ciphertext
                        )
                    )
            audit.record(
                uow,
                actor_id,
                "supplier.credentials_set",
                "supplier",
                supplier_id,
                names=sorted(values),
            )

    def add_offer(self, variant_id: int, data: OfferInput, actor_id: int) -> int:
        with self._uow() as uow:
            variant = uow.get(ProductVariant, variant_id)
            if not variant:
                raise NotFoundError("Variant", str(variant_id))
            self._require(uow, data.supplier_id)
            item = next(
                (
                    p
                    for p in uow.list_all(SupplierProduct)
                    if p.supplier_id == data.supplier_id and p.supplier_sku == data.supplier_sku
                ),
                None,
            )
            if item is None:
                item = SupplierProduct(
                    supplier_id=data.supplier_id,
                    supplier_sku=data.supplier_sku,
                    title=variant.name,
                    last_synced_at=utcnow(),
                )
                uow.add(item)
                uow.flush()
            offer = SupplierOffer(
                variant_id=variant_id,
                supplier_product_id=item.id,
                **data.model_dump(exclude={"supplier_id", "supplier_sku"}),
            )
            uow.add(offer)
            uow.flush()
            uow.add(
                InventorySnapshot(
                    offer_id=offer.id, stock_quantity=offer.stock_quantity, cost=offer.cost
                )
            )
            audit.record(uow, actor_id, "offer.created", "supplier_offer", offer.id)
            # A new offer may add an unauthorized supplier to a product already on sale.
            product = variant.product
            if product in uow.catalog.published_by_brand(product.brand_id):
                withdraw_non_compliant(uow, [product], actor_id)
            return offer.id

    @staticmethod
    def _require(uow: UnitOfWork, supplier_id: int) -> Supplier:
        supplier = uow.get(Supplier, supplier_id)
        if not supplier or supplier.deleted_at is not None:
            raise NotFoundError("Supplier", str(supplier_id))
        return supplier
