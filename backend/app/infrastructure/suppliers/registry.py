"""Builds the adapter of a supplier from its credentials (database first, then env)."""

from collections.abc import Mapping

from app.application.interfaces.supplier_adapter import SupplierAdapter
from app.core.config.settings import Settings
from app.infrastructure.suppliers.mynsu import MynsuAdapter, Transport, urllib_transport
from app.infrastructure.suppliers.pending import BranvasAdapter, MerryshineAdapter


class AdapterRegistry:
    def __init__(self, settings: Settings, transport: Transport = urllib_transport) -> None:
        self._settings = settings
        self.transport = transport

    def environment_credentials(self, adapter_key: str) -> dict[str, str]:
        if adapter_key != "mynsu":
            return {}
        values = {"cid": self._settings.mynsu_cid, "tok": self._settings.mynsu_token}
        return {k: v.get_secret_value() for k, v in values.items() if v.get_secret_value()}

    def build(self, adapter_key: str, stored: Mapping[str, str]) -> SupplierAdapter | None:
        """None for a supplier without any integration: it is purely manual."""

        credentials = {**self.environment_credentials(adapter_key), **stored}
        if adapter_key == "mynsu":
            return MynsuAdapter(credentials, self._settings.mynsu_api_base_url, self.transport)
        if adapter_key == "branvas":
            return BranvasAdapter()
        if adapter_key == "merryshine":
            return MerryshineAdapter()
        return None
