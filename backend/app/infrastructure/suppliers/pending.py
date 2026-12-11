"""Suppliers whose technical documentation has not been obtained yet.

They declare no capability and make no request. Orders and catalog entry for them are
handled by hand (manual mode) until official documentation allows a real adapter.
"""

from app.application.interfaces.supplier_adapter import SupplierAdapter


class BranvasAdapter(SupplierAdapter):
    """https://branvas.com/integrations/api-integration advertises a REST API but
    publishes no base URL, endpoint or authentication scheme."""

    key = "branvas"
    unsupported_reason = "Waiting for Branvas's official API documentation and account access."


class MerryshineAdapter(SupplierAdapter):
    """The AccessKey, Secret and manual are issued only after partnership approval:
    https://www.merryshinewholesale.com/pages/dropshipping-service"""

    key = "merryshine"
    unsupported_reason = "Waiting for Merryshine's partnership approval and API manual."
