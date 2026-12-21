"""Connection tests, catalog synchronisation, imports and the supplier dashboard."""

from collections import defaultdict
from collections.abc import Sequence
from decimal import Decimal

from pydantic import TypeAdapter, ValidationError

from app.application.dto.catalog import Gtin
from app.application.dto.suppliers import (
    CatalogImport,
    ManualProducts,
    PriceFileInput,
    ReturnPolicyInput,
    SupplierCatalogAdd,
)
from app.application.interfaces.supplier_adapter import (
    Capability,
    CatalogItem,
    SupplierAdapter,
    SupplierError,
)
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.cosmetic_service import apply_supplier_ingredients
from app.application.services.currency_service import require_rate
from app.application.services.pricing_service import FeeSchedule, wanted_margin
from app.application.services.publication_service import withdraw_non_compliant
from app.application.services.supplier_access import SupplierAccess, profile_of
from app.application.services.supplier_profile_service import profile_view
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.services.price_file import PriceRow, RowError, UnreadableFile, read_price_file
from app.domain.services.pricing import CostInputs, minimum_selling_price
from app.domain.services.text_search import fold
from app.domain.value_objects.statuses import (
    COSMETIC_TYPES,
    FASHION_TYPES,
    AuthorizationStatus,
    IntegrationState,
    PackagingStatus,
    ProductStatus,
    ProductType,
    QualityStatus,
    SupplierOrderStatus,
    SupplierStatus,
)
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.bundles import SupplierPackagingOption
from app.infrastructure.persistence.models.catalog import (
    BrandAuthorization,
    Category,
    Product,
    ProductImage,
    ProductVariant,
)
from app.infrastructure.persistence.models.fulfillment import SupplierOrder
from app.infrastructure.persistence.models.suppliers import (
    InventorySnapshot,
    QualityVerification,
    Supplier,
    SupplierCredential,
    SupplierOffer,
    SupplierProduct,
    SupplierReturnPolicy,
    SupplierSyncLog,
)
from app.infrastructure.suppliers.registry import COSMETIC_ADAPTERS
from app.infrastructure.suppliers.syncee import SynceeAdapter

ASSUMED_STOCK = "assumed_stock"
REPORTED_STOCK = "reported_stock"  # units the supplier's feed reports
_OPEN = (SupplierOrderStatus.PENDING, SupplierOrderStatus.SUBMITTING)
_BROKEN = (SupplierOrderStatus.FAILED, SupplierOrderStatus.UNKNOWN)
_TRACKED = (SupplierOrderStatus.SUBMITTED, SupplierOrderStatus.CONFIRMED)


class SupplierSyncService:
    def __init__(
        self, uow_factory: UnitOfWorkFactory, access: SupplierAccess, fees: FeeSchedule
    ) -> None:
        self._uow = uow_factory
        self._access = access
        self._fees = fees

    # -- connection ------------------------------------------------------------

    def test_connection(self, supplier_id: int, actor_id: int) -> dict[str, object]:
        with self._uow() as uow:
            adapter = self._access.adapter(uow, self._access.require(uow, supplier_id))
        error = "This supplier has no API integration."
        if adapter is not None:
            try:
                adapter.authenticate()
                error = ""
            except SupplierError as exc:
                error = str(exc)[:500]
        with self._uow() as uow:
            supplier = self._access.require(uow, supplier_id)
            supplier.connection_ok = not error
            supplier.connection_tested_at = utcnow()
            self._log(uow, supplier_id, "connection_test", error, 0)
            audit.record(uow, actor_id, "supplier.connection_tested", "supplier", supplier_id)
        return {"connected": not error, "error": error or None}

    # -- catalog ----------------------------------------------------------------

    def sync_catalog(self, supplier_id: int, actor_id: int | None = None) -> dict[str, object]:
        """One price-list read updates products, prices and availability together."""

        with self._uow() as uow:
            supplier = self._access.require(uow, supplier_id)
            if not supplier.is_active:
                raise ApplicationError(
                    "supplier_disabled", "Enable the supplier first.", status_code=409
                )
            adapter = self._access.adapter(uow, supplier)
            if adapter is not None:
                adapter.brands = self._brands(uow, supplier_id)
                rows = uow.find(SupplierProduct, supplier_id=supplier_id)
                rows.sort(key=lambda p: (p.last_synced_at is not None, p.last_synced_at or 0))
                adapter.known = {
                    p.supplier_sku: (p.title, dict(p.specifications or {}), p.cost, p.currency)
                    for p in rows
                }
        try:
            if adapter is None:
                raise SupplierError("This supplier has no API integration: manual mode.")
            items = adapter.get_products()
        except SupplierError as exc:
            with self._uow() as uow:
                supplier = self._access.require(uow, supplier_id)
                supplier.last_sync_error = str(exc)[:500]
                self._log(uow, supplier_id, "catalog_sync", str(exc), 0)
            raise ApplicationError("supplier_error", str(exc), status_code=502) from exc

        with self._uow() as uow:
            complete = not (adapter and adapter.partial)
            changed, withdrawn = self._store(uow, supplier_id, items, complete=complete)
            supplier = self._access.require(uow, supplier_id)
            supplier.last_sync_at = utcnow()
            supplier.last_sync_error = None
            self._log(uow, supplier_id, "catalog_sync", "", len(items))
            audit.record(
                uow, actor_id, "supplier.catalog_synced", "supplier", supplier_id, items=len(items)
            )
        return {"items": len(items), "offers_updated": changed, "withdrawn_product_ids": withdrawn}

    @staticmethod
    def _brands(uow: UnitOfWork, supplier_id: int) -> list[str]:
        refused = (AuthorizationStatus.REJECTED, AuthorizationStatus.SUSPENDED)
        rows = uow.find(BrandAuthorization, supplier_id=supplier_id)
        return sorted({a.brand.name for a in rows if a.status not in refused})

    def import_file(
        self, supplier_id: int, raw: bytes, data: PriceFileInput, actor_id: int
    ) -> dict[str, object]:
        """The supplier's own price list. One wrong line and nothing is saved."""

        try:
            rows, errors = read_price_file(raw, data.currency)
        except UnreadableFile as exc:
            raise ApplicationError(
                str(exc), "The price file cannot be read.", status_code=422
            ) from exc
        with self._uow() as uow:
            self._access.require(uow, supplier_id)
            known = {p.supplier_sku: p for p in uow.find(SupplierProduct, supplier_id=supplier_id)}
            items: list[CatalogItem] = []
            if not errors:
                for row in rows:
                    item = _file_item(row, known.get(row.sku))
                    if isinstance(item, RowError):
                        errors.append(item)
                    else:
                        items.append(item)
            if errors:
                self._log(uow, supplier_id, "file_import", f"{len(errors)} lignes refusées", 0)
                return {
                    "items": 0,
                    "error_count": len(errors),
                    "errors": [
                        {"line": e.line, "code": e.code, "value": e.value} for e in errors[:50]
                    ],
                }
            changed, withdrawn = self._store(uow, supplier_id, items, complete=data.complete)
            self._log(uow, supplier_id, "file_import", "", len(items))
            audit.record(
                uow,
                actor_id,
                "supplier.file_imported",
                "supplier",
                supplier_id,
                items=len(items),
                complete=data.complete,
            )
            return {
                "items": len(items),
                "created": sum(row.sku not in known for row in rows),
                "error_count": 0,
                "errors": [],
                "offers_updated": changed,
                "withdrawn_product_ids": withdrawn,
            }

    def add_manual_products(
        self, supplier_id: int, data: ManualProducts, actor_id: int
    ) -> dict[str, object]:
        items = [CatalogItem(**p.model_dump()) for p in data.items]
        with self._uow() as uow:
            self._access.require(uow, supplier_id)
            changed, withdrawn = self._store(uow, supplier_id, items, complete=False)
            self._log(uow, supplier_id, "manual_import", "", len(items))
            audit.record(uow, actor_id, "supplier.manual_import", "supplier", supplier_id)
        return {"items": len(items), "offers_updated": changed, "withdrawn_product_ids": withdrawn}

    def refresh_product(self, supplier_id: int, product_id: str, removed: bool = False) -> int:
        """One product read again at the supplier (or removed from its store): its variants are
        updated, and those it no longer has are out of stock. Returns the variants read."""

        with self._uow() as uow:
            supplier = self._access.require(uow, supplier_id)
            adapter = self._access.adapter(uow, supplier) if supplier.is_active else None
        if adapter is None:
            return 0
        items = [] if removed else adapter.get_product_variants(product_id)
        with self._uow() as uow:
            self._store(uow, supplier_id, items, complete=True, product_id=product_id)
            self._log(uow, supplier_id, "product_webhook", "", len(items))
        return len(items)

    def add_to_catalog(
        self, supplier_id: int, data: SupplierCatalogAdd, actor_id: int
    ) -> dict[str, list[str]]:
        """Puts products in the supplier's own catalog (Syncee); they arrive with the next read."""

        with self._uow() as uow:
            adapter = self._access.adapter(uow, self._access.require(uow, supplier_id))
        if not isinstance(adapter, SynceeAdapter):
            raise ApplicationError(
                "unsupported", "Only Syncee has catalogs to fill.", status_code=409
            )
        try:
            result = adapter.add_to_catalog(data.product_ids)
        except SupplierError as exc:
            with self._uow() as uow:
                self._log(uow, supplier_id, "catalog_add", str(exc), 0)
            raise ApplicationError("supplier_error", str(exc), status_code=502) from exc
        with self._uow() as uow:
            self._log(uow, supplier_id, "catalog_add", "", len(result["added"]))
            audit.record(
                uow,
                actor_id,
                "supplier.catalog_add",
                "supplier",
                supplier_id,
                asked=len(data.product_ids),
                added=len(result["added"]),
            )
        return result

    def _store(
        self,
        uow: UnitOfWork,
        supplier_id: int,
        items: Sequence[CatalogItem],
        *,
        complete: bool,
        product_id: str | None = None,
    ) -> tuple[int, list[int]]:
        """Upsert by (supplier, SKU); with a complete list (of one product when `product_id`
        is given), what vanished is out of stock."""

        known = {p.supplier_sku: p for p in uow.find(SupplierProduct, supplier_id=supplier_id)}
        offers: dict[int, list[SupplierOffer]] = defaultdict(list)
        for offer in uow.list_all(SupplierOffer):
            offers[offer.supplier_product_id].append(offer)
        now = utcnow()
        changed = 0
        seen = set()
        for item in items:
            seen.add(item.sku)
            row = known.get(item.sku)
            if row is None:
                row = known[item.sku] = SupplierProduct(
                    supplier_id=supplier_id, supplier_sku=item.sku, title=item.title[:300]
                )
                uow.add(row)
            elif row.verification and (row.material_claim, row.title) != (
                item.material_claim[:100],
                item.title[:300],
            ):
                # The evidence was reviewed against another claim.
                row.verification.status = QualityStatus.PENDING_VERIFICATION
                row.verification.notes = "The supplier changed the title or material claim."
            assumed = (row.specifications or {}).get(ASSUMED_STOCK)
            if item.stock_quantity is not None:
                assumed = None  # a real count replaces the operator's assumption
            row.title = item.title[:300]
            row.external_id = item.product_id[:150]
            row.option_label = item.option_label[:100]
            row.description = item.description or row.description
            row.material_claim = item.material_claim[:100]
            row.finish = item.finish[:100]
            row.cost, row.currency, row.in_stock = item.cost, item.currency, item.in_stock
            row.image_urls = list(item.image_urls) or row.image_urls
            reported = item.stock_quantity
            row.specifications = (
                dict(item.specifications)
                | ({ASSUMED_STOCK: assumed} if assumed else {})
                | ({REPORTED_STOCK: str(reported)} if reported is not None else {})
            )
            row.last_synced_at = now
            if row.id is not None:
                changed += sum(self._refresh(uow, o, row) for o in offers[row.id])
        uow.flush()
        for item in items:
            if item.specifications.get("inci"):
                apply_supplier_ingredients(uow, known[item.sku], item.specifications["inci"])
        if complete:
            for sku, row in known.items():
                if sku not in seen and product_id in (None, row.external_id):
                    row.in_stock = False
                    changed += sum(self._refresh(uow, o, row) for o in offers[row.id])
        return changed, withdraw_non_compliant(uow, uow.catalog.all_published(), None)

    @staticmethod
    def _refresh(uow: UnitOfWork, offer: SupplierOffer, row: SupplierProduct) -> bool:
        quantity = 0
        specifications = row.specifications or {}
        if row.in_stock and REPORTED_STOCK in specifications:
            quantity = int(specifications[REPORTED_STOCK])
        elif row.in_stock:
            assumed = int(specifications.get(ASSUMED_STOCK, "1"))
            quantity = offer.stock_quantity or assumed
        cost = row.cost if row.cost is not None else offer.cost
        if (offer.stock_quantity, offer.cost) == (quantity, cost):
            return False
        offer.stock_quantity, offer.cost = quantity, cost
        uow.add(InventorySnapshot(offer_id=offer.id, stock_quantity=quantity, cost=cost))
        return True

    def import_to_catalog(self, supplier_id: int, data: CatalogImport, actor_id: int) -> int:
        """Creates a DRAFT, filled from the supplier where the form leaves a field empty.

        Publication still requires images and verified quality.
        """

        self._check_destinations(supplier_id, data.destination_countries)
        with self._uow() as uow:
            supplier = self._access.require(uow, supplier_id)
            rows = uow.find(SupplierProduct, supplier_id=supplier_id, external_id=data.external_id)
            if not rows:
                raise NotFoundError("Supplier product", data.external_id)
            if any(uow.find(SupplierOffer, supplier_product_id=r.id) for r in rows):
                raise ApplicationError(
                    "already_imported",
                    "This supplier product is already in the catalog.",
                    status_code=409,
                )
            if not uow.brands.get(data.brand_id):
                raise NotFoundError("Brand", str(data.brand_id))
            if not uow.get(Category, data.category_id):
                raise NotFoundError("Category", str(data.category_id))
            title = data.title or rows[0].title[:200]
            slug = data.slug or "-".join(fold(title))[:100].strip("-") or "produit"
            if uow.find(Product, slug=slug):
                slug = f"{slug}-{'-'.join(fold(data.external_id))}"[:120]
            price = data.price or self._suggested_price(uow, rows, data)
            product = Product(
                brand_id=data.brand_id,
                category_id=data.category_id,
                title=title,
                slug=slug,
                description=data.description or rows[0].description or "",
                product_type=data.product_type,
            )
            images = data.image_urls or list(rows[0].image_urls or [])
            product.images = [
                ProductImage(url=url, alt_text=product.title, position=i)
                for i, url in enumerate(images)
            ]
            fashion = data.product_type in FASHION_TYPES
            product.variants = [
                ProductVariant(
                    sku=f"{supplier.code}-{row.supplier_sku}".upper()[:80],
                    name=(row.option_label or "Taille unique")[:150],
                    **_variant_facts(row, fashion),
                    gtin=_barcode(row),
                    price=price,
                    currency=data.price_currency,
                )
                for row in rows
            ]
            uow.add(product)
            uow.flush()
            for row, variant in zip(rows, product.variants, strict=True):
                reported = (row.specifications or {}).get(REPORTED_STOCK)
                stock = data.stock_when_available if row.in_stock else 0
                if reported is not None:
                    stock = int(reported) if row.in_stock else 0
                else:
                    row.specifications = dict(row.specifications or {}) | {
                        ASSUMED_STOCK: str(data.stock_when_available)
                    }
                uow.add(
                    SupplierOffer(
                        variant_id=variant.id,
                        supplier_product_id=row.id,
                        cost=row.cost,
                        currency=row.currency,
                        shipping_cost=data.shipping_cost,
                        stock_quantity=stock,
                        destination_countries=list(data.destination_countries),
                    )
                )
                if row.verification is None and data.product_type is ProductType.JEWELRY:
                    row.verification = QualityVerification()
            audit.record(uow, actor_id, "product.imported", "product", product.id)
            return product.id

    def _suggested_price(
        self, uow: UnitOfWork, rows: Sequence[SupplierProduct], data: CatalogImport
    ) -> Decimal:
        """The lowest price that keeps the target margin after fees, for the dearest model."""

        costs = [(r.cost, r.currency) for r in rows if r.cost is not None and r.currency]
        if not costs:
            raise ApplicationError(
                "price_required", "The supplier gives no cost: enter a price.", status_code=422
            )
        cost, currency = max(costs, key=lambda c: c[0])
        inputs = CostInputs(
            supplier_cost=cost,
            supplier_shipping=data.shipping_cost,
            fx_rate=require_rate(uow, currency, data.price_currency),
            fee_rate=self._fees.rate,
            fee_fixed=self._fees.fixed,
        )
        return minimum_selling_price(inputs, wanted_margin(uow, data.category_id, self._fees))

    # -- shipping -------------------------------------------------------------------

    def _shipping_adapter(self, supplier_id: int) -> SupplierAdapter | None:
        with self._uow() as uow:
            adapter = self._access.adapter(uow, self._access.require(uow, supplier_id))
        return adapter if adapter and Capability.SHIPPING_RATES in adapter.capabilities else None

    def _check_destinations(self, supplier_id: int, countries: Sequence[str]) -> None:
        """A supplier that publishes its shipping countries must list every destination."""

        adapter = self._shipping_adapter(supplier_id)
        if adapter is None:
            return  # nothing published: the operator answers for the destinations
        try:
            served = adapter.shipping_destinations()
        except SupplierError as exc:
            raise ApplicationError("supplier_error", str(exc), status_code=502) from exc
        refused = sorted(set(countries) - served)
        if refused:
            raise ApplicationError(
                "destination_not_served",
                f"The supplier does not list these countries: {', '.join(refused)}.",
                status_code=409,
            )

    def shipping(self, supplier_id: int) -> dict[str, object]:
        """The countries the supplier itself publishes, Canada and the US first."""

        adapter = self._shipping_adapter(supplier_id)
        if adapter is None:
            return {"published": False, "destinations": [], "CA": None, "US": None}
        try:
            served = adapter.shipping_destinations()
        except SupplierError as exc:
            raise ApplicationError("supplier_error", str(exc), status_code=502) from exc
        return {
            "published": True,
            "destinations": sorted(served),
            "CA": "CA" in served,
            "US": "US" in served,
        }

    def quote_shipping(self, supplier_id: int, country: str, quantity: int) -> dict[str, object]:
        adapter = self._shipping_adapter(supplier_id)
        if adapter is None:
            raise ApplicationError(
                "no_shipping_rates", "This supplier publishes no shipping rates.", status_code=409
            )
        try:
            quote = adapter.quote_shipping(country, quantity)
        except SupplierError as exc:
            raise ApplicationError("supplier_error", str(exc), status_code=502) from exc
        return {
            "country": quote.country,
            "fee": str(quote.fee),
            "currency": quote.currency,
            "parcels": quote.parcels,
        }

    # -- credentials and policy ---------------------------------------------------

    def revoke_credentials(self, supplier_id: int, actor_id: int) -> None:
        """Delete our copies. The key must also be rotated at the supplier."""

        with self._uow() as uow:
            supplier = self._access.require(uow, supplier_id)
            for credential in uow.find(SupplierCredential, supplier_id=supplier_id):
                uow.delete(credential)
            supplier.connection_ok = None
            audit.record(uow, actor_id, "supplier.credentials_revoked", "supplier", supplier_id)

    def set_return_policy(self, supplier_id: int, data: ReturnPolicyInput, actor_id: int) -> None:
        with self._uow() as uow:
            self._access.require(uow, supplier_id)
            rows = uow.find(SupplierReturnPolicy, supplier_id=supplier_id)
            policy = rows[0] if rows else SupplierReturnPolicy(supplier_id=supplier_id)
            for field, value in data.model_dump().items():
                setattr(policy, field, value)
            uow.add(policy)
            audit.record(uow, actor_id, "supplier.return_policy_set", "supplier", supplier_id)

    # -- dashboard ------------------------------------------------------------------

    def overview(self) -> list[dict[str, object]]:
        with self._uow() as uow:
            return [self._card(uow, s) for s in uow.list_all(Supplier) if s.deleted_at is None]

    def detail(self, supplier_id: int) -> dict[str, object]:
        with self._uow() as uow:
            supplier = self._access.require(uow, supplier_id)
            logs = uow.find(SupplierSyncLog, supplier_id=supplier_id)[-30:]
            policy = uow.find(SupplierReturnPolicy, supplier_id=supplier_id)
            return {
                **self._card(uow, supplier),
                "logs": [
                    {
                        "operation": log.operation,
                        "succeeded": log.succeeded,
                        "message": log.message,
                        "items": log.item_count,
                        "at": log.created_at.isoformat() + "Z",
                    }
                    for log in reversed(logs)
                ],
                "profile": profile_view(uow, supplier_id),
                "return_policy": None
                if not policy
                else {name: getattr(policy[0], name) for name in ReturnPolicyInput.model_fields},
            }

    def _card(self, uow: UnitOfWork, supplier: Supplier) -> dict[str, object]:
        adapter = self._access.registry.build(supplier.adapter_key, {})
        capabilities = sorted(adapter.capabilities) if adapter else []
        missing = self._access.missing_credentials(uow, supplier)
        if adapter is None:
            integration = "MANUAL_ONLY"
        else:
            integration = "IMPLEMENTED" if capabilities else "WAITING_FOR_SUPPLIER_ACCESS"
        if not (adapter and adapter.credential_names):
            credentials = "NOT_APPLICABLE"
        else:
            credentials = "MISSING" if missing else "CONFIGURED"
        connection = {None: "NEVER_TESTED", True: "CONNECTED", False: "FAILED"}
        state = integration_state(
            adapter, bool(missing), supplier.connection_ok, supplier.last_sync_at is not None
        )
        if state is IntegrationState.TESTED:
            state = IntegrationState.ACTIVE if supplier.is_active else IntegrationState.DISABLED
        products = uow.find(SupplierProduct, supplier_id=supplier.id)
        ids = {p.id for p in products}
        sold = [
            (o, variant.product)
            for o in uow.list_all(SupplierOffer)
            if o.supplier_product_id in ids
            and (variant := uow.get(ProductVariant, o.variant_id)) is not None
        ]
        live = {
            o.supplier_product_id
            for o, product in sold
            if o.is_active and product.status is ProductStatus.PUBLISHED
        }
        profile = profile_of(uow, supplier.id)
        kinds = {product.product_type for _, product in sold}
        kinds |= {ProductType(kind) for kind in (profile.product_types if profile else [])}
        cosmetics = supplier.adapter_key in COSMETIC_ADAPTERS or bool(kinds & COSMETIC_TYPES)
        orders = uow.find(SupplierOrder, supplier_id=supplier.id)
        options = uow.find(SupplierPackagingOption, supplier_id=supplier.id)
        return {
            "id": supplier.id,
            "name": supplier.name,
            "code": supplier.code,
            "adapter_key": supplier.adapter_key,
            "is_active": supplier.is_active,
            "integration": integration,
            "state": state.value,
            "cosmetics": cosmetics,
            # Items reviewed as jewelry: the default, unless it only sells cosmetics.
            "jewelry": not cosmetics or ProductType.JEWELRY in kinds,
            "verification": (profile.status if profile else SupplierStatus.NOT_VERIFIED).value,
            "product_types": sorted(kinds),
            # What it can make to our brand: read on its site, or confirmed in writing.
            "branding": [
                {"capability": o.capability.value, "status": o.status.value}
                for o in sorted(options, key=lambda o: o.capability.value)
                if o.status is not PackagingStatus.NOT_OFFERED
            ],
            "website": profile.website if profile else "",
            # As the supplier states it: empty means not known, not "nowhere".
            "delivery_countries": profile.delivery_countries if profile else [],
            "mode": "AUTOMATIC" if "create_order" in capabilities else "MANUAL_MODE",
            "capabilities": capabilities,
            "credentials": credentials,
            "credential_names": list(adapter.credential_names) if adapter else [],
            "missing_credentials": missing,
            "connection": connection[supplier.connection_ok],
            "connection_tested_at": _iso(supplier.connection_tested_at),
            "last_sync_at": _iso(supplier.last_sync_at),
            "last_sync_error": supplier.last_sync_error,
            "products_imported": len(products),
            "products_active": len(live),
            "pending_orders": sum(o.status in _OPEN for o in orders),
            "failed_orders": sum(o.status in _BROKEN for o in orders),
            "tracked_orders": sum(o.status in _TRACKED for o in orders),
        }

    @staticmethod
    def _log(uow: UnitOfWork, supplier_id: int, operation: str, error: str, count: int) -> None:
        uow.add(
            SupplierSyncLog(
                supplier_id=supplier_id,
                operation=operation,
                succeeded=not error,
                message=error[:500],
                item_count=count,
            )
        )


def _file_item(row: PriceRow, known: SupplierProduct | None) -> CatalogItem | RowError:
    """A line of the file over what is already stored: a stock file keeps titles and costs."""

    cost, currency = row.cost, row.currency
    if cost is None and known is not None:
        cost, currency = known.cost, known.currency or ""
    in_stock, quantity = row.in_stock, row.quantity
    old = dict((known.specifications if known else None) or {})
    reported = old.pop(REPORTED_STOCK, None)
    old.pop(ASSUMED_STOCK, None)  # _store carries it over
    if in_stock is None and known is not None:
        in_stock, quantity = known.in_stock, int(reported) if reported is not None else None
    title = row.texts.get("title") or (known.title if known else "")
    for missing, code in ((not title, "missing_title"), (cost is None, "missing_cost")):
        if missing:
            return RowError(row.line, code, row.sku)
    if in_stock is None or cost is None:
        return RowError(row.line, "missing_stock", row.sku)

    def kept(name: str, stored: str | None) -> str:
        return row.texts.get(name) or stored or ""

    return CatalogItem(
        sku=row.sku,
        product_id=kept("product_id", known.external_id if known else None) or row.sku,
        title=title,
        option_label=kept("option_label", known.option_label if known else None),
        cost=cost,
        currency=currency,
        in_stock=in_stock,
        stock_quantity=quantity,
        material_claim=kept("material_claim", known.material_claim if known else None),
        finish=kept("finish", known.finish if known else None),
        description=row.texts.get("description", "")[:20_000],
        image_urls=row.images[:10],
        specifications=old
        | {k: row.texts[k][:300] for k in ("ean", "brand", "category") if k in row.texts},
    )


# The supplier's own option names (Syncee "option_Size", ...), English or French.
_OPTION_FIELDS = {
    "size": "size",
    "taille": "size",
    "pointure": "size",
    "shoe size": "size",
    "color": "color",
    "colour": "color",
    "couleur": "color",
    "width": "width",
    "largeur": "width",
}
_GRAMS = {"g": Decimal(1), "kg": Decimal(1000), "lb": Decimal("453.592"), "oz": Decimal("28.3495")}


def _variant_facts(row: SupplierProduct, fashion: bool) -> dict[str, object]:
    """What the supplier states for one variant: its weight and, for fashion, which option is
    the colour, the size or the width. An option it does not name stays in the variant name."""

    specifications = row.specifications or {}
    facts: dict[str, object] = {"attributes": {"finish": row.finish} if row.finish else {}}
    amount, _, unit = str(specifications.get("weight") or "").strip().partition(" ")
    try:
        grams = Decimal(amount.replace(",", ".")) * _GRAMS[unit.strip().lower()]
        if 0 < grams <= 1_000_000:
            facts["weight_g"] = int(grams.to_integral_value())
    except (KeyError, ArithmeticError):
        pass  # no weight, or a unit we do not know: entered by hand
    if fashion:
        for key, value in specifications.items():
            field = _OPTION_FIELDS.get(key.removeprefix("option_").strip().lower())
            if key.startswith("option_") and field and str(value).strip():
                if field == "color":
                    facts["color"] = str(value).strip()[:60]
                else:
                    facts["attributes"][field] = str(value).strip()[:100]  # type: ignore[index]
    return facts


def _barcode(row: SupplierProduct) -> str | None:
    specifications = row.specifications or {}
    try:
        return TypeAdapter(Gtin).validate_python(
            specifications.get("ean") or specifications.get("barcode")
        )
    except ValidationError:
        return None  # unknown or mistyped: entered by hand on the product's page


def integration_state(
    adapter: SupplierAdapter | None, credentials_missing: bool, connected: bool | None, synced: bool
) -> IntegrationState:
    """Never further than what a real call has proven; ACTIVE/DISABLED refine TESTED."""

    if adapter is None:
        return IntegrationState.MANUAL_MODE
    if not adapter.capabilities:
        return IntegrationState(adapter.waiting_for)
    if credentials_missing:
        return IntegrationState.WAITING_FOR_ACCESS
    if not connected:
        return IntegrationState.CONFIGURED
    return IntegrationState.TESTED if synced else IntegrationState.CONNECTED


def _iso(value: object) -> str | None:
    return None if value is None else f"{value.isoformat()}Z"  # type: ignore[attr-defined]
