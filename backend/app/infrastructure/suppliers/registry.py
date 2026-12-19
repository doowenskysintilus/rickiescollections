"""Builds the adapter of a supplier from its credentials (database first, then env)."""

from collections.abc import Mapping

from app.application.interfaces.supplier_adapter import SupplierAdapter
from app.core.config.settings import Settings
from app.infrastructure.suppliers.cjdropshipping import CjDropshippingAdapter
from app.infrastructure.suppliers.cosmeticwholesale import CosmeticWholesaleAdapter
from app.infrastructure.suppliers.dropfragrance import DropFragranceAdapter
from app.infrastructure.suppliers.mynsu import MynsuAdapter, Transport, urllib_transport
from app.infrastructure.suppliers.pending import (
    BeautyDropshippingAdapter,
    BranvasAdapter,
    MerryshineAdapter,
)
from app.infrastructure.suppliers.syncee import SynceeAdapter

# Suppliers whose items need a cosmetic compliance record (INCI, markets...).
COSMETIC_ADAPTERS = frozenset({"cosmeticwholesale", "beautydropshipping", "jubilee"})


class AdapterRegistry:
    def __init__(self, settings: Settings, transport: Transport = urllib_transport) -> None:
        self._settings = settings
        self.transport = transport

    def environment_credentials(self, adapter_key: str) -> dict[str, str]:
        settings = self._settings
        values = {
            "mynsu": {"cid": settings.mynsu_cid, "tok": settings.mynsu_token},
            "cosmeticwholesale": {"token": settings.cosmetic_wholesale_token},
            "dropfragrance": {"api_key": settings.dropfragrance_api_key},
            "cjdropshipping": {"api_key": settings.cj_api_key},
            "syncee": {"token": settings.syncee_api_token},
        }.get(adapter_key, {})
        return {k: v.get_secret_value() for k, v in values.items() if v.get_secret_value()}

    def build(self, adapter_key: str, stored: Mapping[str, str]) -> SupplierAdapter | None:
        """None for a supplier without any integration (Jubilee): it is purely manual."""

        credentials = {**self.environment_credentials(adapter_key), **stored}
        if adapter_key == "mynsu":
            return MynsuAdapter(credentials, self._settings.mynsu_api_base_url, self.transport)
        if adapter_key == "cosmeticwholesale":
            return CosmeticWholesaleAdapter(
                credentials, self._settings.cosmetic_wholesale_api_base_url, self.transport
            )
        if adapter_key == "dropfragrance":
            return DropFragranceAdapter(
                credentials, self._settings.dropfragrance_api_base_url, self.transport
            )
        if adapter_key == "cjdropshipping":
            return CjDropshippingAdapter(
                credentials,
                self._settings.cj_api_base_url,
                self.transport,
                from_country=self._settings.cj_from_country,
                logistic_name=self._settings.cj_logistic_name,
                sandbox=self._settings.cj_sandbox,
            )
        if adapter_key == "syncee":
            return SynceeAdapter(credentials, self._settings.syncee_api_base_url, self.transport)
        pending: dict[str, type[SupplierAdapter]] = {
            "branvas": BranvasAdapter,
            "merryshine": MerryshineAdapter,
            "beautydropshipping": BeautyDropshippingAdapter,
        }
        return pending[adapter_key]() if adapter_key in pending else None
