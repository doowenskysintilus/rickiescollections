"""Loads a supplier together with a ready adapter built from its credentials."""

from collections.abc import Mapping
from typing import Protocol

from app.application.interfaces.supplier_adapter import SupplierAdapter
from app.application.interfaces.unit_of_work import UnitOfWork
from app.core.exceptions.errors import NotFoundError
from app.domain.value_objects.statuses import SupplierStatus
from app.infrastructure.persistence.models.suppliers import (
    Supplier,
    SupplierCredential,
    SupplierProfile,
)


class Cipher(Protocol):
    def encrypt(self, plaintext: str) -> bytes: ...
    def decrypt(self, ciphertext: bytes) -> str: ...


class Registry(Protocol):
    def environment_credentials(self, adapter_key: str) -> dict[str, str]: ...
    def build(self, adapter_key: str, stored: Mapping[str, str]) -> SupplierAdapter | None: ...


def profile_of(uow: UnitOfWork, supplier_id: int) -> SupplierProfile | None:
    rows = uow.find(SupplierProfile, supplier_id=supplier_id)
    return rows[0] if rows else None


def status_of(uow: UnitOfWork, supplier_id: int) -> SupplierStatus:
    profile = profile_of(uow, supplier_id)
    return profile.status if profile else SupplierStatus.NOT_VERIFIED


class SupplierAccess:
    def __init__(self, cipher: Cipher, registry: Registry) -> None:
        self.cipher = cipher
        self.registry = registry

    @staticmethod
    def require(uow: UnitOfWork, supplier_id: int) -> Supplier:
        supplier = uow.get(Supplier, supplier_id)
        if not supplier or supplier.deleted_at is not None:
            raise NotFoundError("Supplier", str(supplier_id))
        return supplier

    def adapter(self, uow: UnitOfWork, supplier: Supplier) -> SupplierAdapter | None:
        stored = {
            c.name: self.cipher.decrypt(c.ciphertext)
            for c in uow.find(SupplierCredential, supplier_id=supplier.id)
        }
        return self.registry.build(supplier.adapter_key, stored)

    def missing_credentials(self, uow: UnitOfWork, supplier: Supplier) -> list[str]:
        adapter = self.registry.build(supplier.adapter_key, {})
        if adapter is None or not adapter.credential_names:
            return []
        names = {c.name for c in uow.find(SupplierCredential, supplier_id=supplier.id)}
        names |= set(self.registry.environment_credentials(supplier.adapter_key))
        return [name for name in adapter.credential_names if name not in names]
