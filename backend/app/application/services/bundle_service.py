"""Bundles: administration, margins, storefront views and supplier packaging profiles."""

from collections.abc import Sequence
from dataclasses import asdict
from decimal import Decimal

from app.application.dto.bundles import BundleInput, PackagingOptionInput
from app.application.interfaces.unit_of_work import UnitOfWork, UnitOfWorkFactory
from app.application.services import audit
from app.application.services.availability import ranked_offers, sellable_variant
from app.application.services.bundle_rules import (
    Line,
    assembly_option,
    bundle_price,
    chosen_lines,
    gaps,
    in_stock,
    packaging_price,
    packers,
    worth,
)
from app.application.services.catalog_service import volume_text
from app.application.services.currency_service import convert, find_rate, require_rate
from app.application.services.english_texts import category_name_en, english, options_en
from app.application.services.price_view import current_price, price_in
from app.application.services.pricing_service import FeeSchedule
from app.application.services.seller_program import highest_commission
from app.core.exceptions.errors import ApplicationError, NotFoundError
from app.domain.services.bundles import CARDS, KITTING
from app.domain.services.pricing import CostInputs, analyze
from app.domain.services.text_search import matches, terms
from app.domain.value_objects.statuses import BundlePricing, BundleStatus, PackagingCapability
from app.infrastructure.persistence.models.bundles import (
    Bundle,
    BundleItem,
    BundlePackaging,
    BundleVariant,
    SupplierPackagingOption,
)
from app.infrastructure.persistence.models.catalog import ProductVariant
from app.infrastructure.persistence.models.suppliers import Supplier

_PLAIN = (
    "title",
    "slug",
    "description",
    "title_en",
    "description_en",
    "image_url",
    "bundle_type",
    "assembly_supplier_id",
    "currency",
    "pricing",
    "fixed_price",
    "discount_percent",
    "destination_countries",
)


class BundleService:
    def __init__(self, uow_factory: UnitOfWorkFactory, fees: FeeSchedule) -> None:
        self._uow = uow_factory
        self._fees = fees

    # -- supplier packaging -----------------------------------------------------

    def packaging_profile(self, supplier_id: int) -> dict[str, object]:
        """Every capability is listed, so that what nobody verified stays visible."""

        with self._uow() as uow:
            self._supplier(uow, supplier_id)
            known = {
                o.capability: o for o in uow.find(SupplierPackagingOption, supplier_id=supplier_id)
            }
            return {
                "items": [_option_view(known[c]) for c in PackagingCapability if c in known],
                "unverified": [c.value for c in PackagingCapability if c not in known],
            }

    def save_packaging(self, supplier_id: int, data: PackagingOptionInput, actor_id: int) -> int:
        with self._uow() as uow:
            self._supplier(uow, supplier_id)
            values = data.model_dump() | {"source_url": data.source_url or ""}
            values["product_types"] = [t.value for t in data.product_types]
            rows = uow.find(
                SupplierPackagingOption, supplier_id=supplier_id, capability=data.capability
            )
            option = rows[0] if rows else SupplierPackagingOption(supplier_id=supplier_id)
            for name, value in values.items():
                setattr(option, name, value)
            uow.add(option)
            uow.flush()
            audit.record(
                uow,
                actor_id,
                "supplier_packaging.saved",
                "supplier_packaging_option",
                option.id,
                capability=data.capability.value,
                status=data.status.value,
            )
            return option.id

    def packaging_options(self) -> dict[str, object]:
        """All recorded options and the suppliers, for the bundle form."""

        with self._uow() as uow:
            names = {s.id: s.name for s in uow.list_all(Supplier)}
            return {
                "suppliers": [{"id": key, "name": name} for key, name in names.items()],
                "packaging": [
                    _option_view(o) | {"supplier": names.get(o.supplier_id, "")}
                    for o in uow.list_all(SupplierPackagingOption)
                ],
            }

    # -- administration ---------------------------------------------------------

    def create(self, data: BundleInput, actor_id: int) -> int:
        with self._uow() as uow:
            bundle = Bundle()
            self._fill(uow, bundle, data)
            uow.add(bundle)
            uow.flush()
            audit.record(uow, actor_id, "bundle.created", "bundle", bundle.id)
            return bundle.id

    def update(self, bundle_id: int, data: BundleInput, actor_id: int) -> dict[str, object]:
        """An active bundle that no longer complies goes back to draft."""

        with self._uow() as uow:
            bundle = self._bundle(uow, bundle_id)
            self._fill(uow, bundle, data)
            uow.flush()
            found = gaps(uow, bundle)
            if found and bundle.status is BundleStatus.ACTIVE:
                bundle.status = BundleStatus.DRAFT
            audit.record(uow, actor_id, "bundle.updated", "bundle", bundle.id)
            return {"status": bundle.status.value, "gaps": found}

    def activate(self, bundle_id: int, active: bool, actor_id: int) -> None:
        with self._uow() as uow:
            bundle = self._bundle(uow, bundle_id)
            if active and (found := gaps(uow, bundle)):
                raise ApplicationError("bundle_incomplete", " ".join(found), status_code=409)
            bundle.status = BundleStatus.ACTIVE if active else BundleStatus.DISABLED
            audit.record(
                uow, actor_id, "bundle.status", "bundle", bundle.id, status=bundle.status.value
            )

    def admin_list(self) -> list[dict[str, object]]:
        with self._uow() as uow:
            return [
                {
                    "id": b.id,
                    "title": b.title,
                    "slug": b.slug,
                    "bundle_type": b.bundle_type.value,
                    "status": b.status.value,
                    "physical": b.assembly_supplier_id is not None,
                    "items": len(b.items),
                    "gaps": gaps(uow, b),
                }
                for b in uow.find(Bundle)
            ]

    def admin_view(self, bundle_id: int, tax_rate: Decimal) -> dict[str, object]:
        with self._uow() as uow:
            b = self._bundle(uow, bundle_id)
            return {
                "id": b.id,
                "status": b.status.value,
                **{name: _plain(getattr(b, name)) for name in _PLAIN},
                "items": [
                    {
                        "label": item.label,
                        "quantity": item.quantity,
                        "variant_ids": [v.variant_id for v in item.variants],
                    }
                    for item in b.items
                ],
                "packaging": [
                    {
                        "option_id": row.option_id,
                        "label": row.label,
                        "price": str(row.price),
                        "included": row.included,
                    }
                    for row in b.packaging
                ],
                "gaps": gaps(uow, b),
                "margins": [self._margin(uow, b, c, tax_rate) for c in b.destination_countries],
                "preview": _public(uow, b, b.currency),
            }

    def variant_choices(self) -> list[dict[str, object]]:
        """Published variants an administrator can put in a bundle."""

        with self._uow() as uow:
            names = {s.id: s.name for s in uow.list_all(Supplier)}
            return [
                {
                    "id": v.id,
                    "title": f"{product.title} ({v.name})",
                    "product_type": product.product_type.value,
                    "price": str(current_price(v)),
                    "currency": v.currency,
                    "suppliers": sorted(
                        {
                            names.get(o.supplier_product.supplier_id, "")
                            for o in uow.catalog.active_offers(v.id)
                        }
                    ),
                }
                for product in uow.catalog.all_published()
                for v in product.variants
                if v.is_active and v.deleted_at is None
            ]

    # -- storefront -------------------------------------------------------------

    def storefront(self, currency: str, search: str | None = None) -> list[dict[str, object]]:
        # shortcut: rules are recomputed for each bundle, cache them beyond ~100 active bundles
        with self._uow() as uow:
            return [
                _public(uow, b, currency)
                for b in uow.find(Bundle, status=BundleStatus.ACTIVE)
                if (not search or _mentions(uow, b, search)) and not gaps(uow, b)
            ]

    def by_slug(self, slug: str, currency: str) -> dict[str, object]:
        with self._uow() as uow:
            found = uow.find(Bundle, slug=slug, status=BundleStatus.ACTIVE)
            if not found or gaps(uow, found[0]):
                raise NotFoundError("Bundle", slug)
            return _public(uow, found[0], currency)

    # -- helpers ----------------------------------------------------------------

    def _margin(
        self, uow: UnitOfWork, bundle: Bundle, country: str, tax_rate: Decimal
    ) -> dict[str, object]:
        """Worst case: the least profitable choice of each item, one shipping fee per unit."""

        prefer = packers([row for row in bundle.packaging if row.included])
        keep = Decimal("0")  # share of a component's own price that reaches the bundle price
        if bundle.pricing is BundlePricing.PERCENT_OFF:
            keep = 1 - bundle.discount_percent / 100
        cost = shipping = Decimal("0")
        picked: list[int] = []
        for item in bundle.items:
            options = []
            for choice in item.variants:
                variant = sellable_variant(uow, choice.variant_id)
                offers = ranked_offers(
                    uow, choice.variant_id, country, bundle.assembly_supplier_id, prefer
                )
                if variant is None or not offers:
                    return {"country": country, "error": "component_unavailable"}
                fx = find_rate(uow, offers[0].currency, bundle.currency)
                try:
                    alone = price_in(uow, variant, bundle.currency).current
                except ApplicationError:
                    fx = None
                if fx is None:
                    return {"country": country, "error": "exchange_rate_missing"}
                landed = (offers[0].cost * fx, offers[0].shipping_cost * fx)
                options.append((alone * keep - sum(landed), variant.id, landed))
            if not options:
                return {"country": country, "error": "component_unavailable"}
            _, variant_id, (unit_cost, unit_shipping) = min(options)
            picked.append(variant_id)
            cost += unit_cost * item.quantity
            shipping += unit_shipping * item.quantity
        lines = chosen_lines(uow, bundle, picked) or []
        price = bundle_price(uow, bundle, lines, bundle.currency)
        included = [row.option for row in bundle.packaging if row.included]
        if kitting := assembly_option(uow, bundle):
            included.append(kitting)
        packaging = Decimal("0")
        for option in included:
            fx = find_rate(uow, option.currency, bundle.currency)
            if fx is None:
                return {"country": country, "error": "exchange_rate_missing"}
            packaging += (option.unit_price or Decimal("0")) * fx
        revenue = price + packaging_price(
            uow, bundle, [row for row in bundle.packaging if row.included], bundle.currency
        )
        if revenue <= 0:
            return {"country": country, "error": "price_missing"}
        result = analyze(
            revenue,
            CostInputs(
                supplier_cost=cost + packaging,
                supplier_shipping=shipping,
                fx_rate=Decimal("1"),
                fee_rate=self._fees.rate,
                fee_fixed=self._fees.fixed,
                tax_rate=tax_rate,
                commission_rate=highest_commission(uow),
            ),
        )
        cent = Decimal("0.01")
        return {
            "country": country,
            "currency": bundle.currency,
            "component_cost": str(cost.quantize(cent)),
            "supplier_shipping": str(shipping.quantize(cent)),
            "packaging_cost": str(packaging.quantize(cent)),
            **{k: str(v) for k, v in asdict(result).items()},
            "profitable": result.net_contribution >= revenue * self._fees.min_margin,
        }

    @staticmethod
    def _fill(uow: UnitOfWork, bundle: Bundle, data: BundleInput) -> None:
        if data.assembly_supplier_id is not None:
            BundleService._supplier(uow, data.assembly_supplier_id)
        for variant_id in {v for item in data.items for v in item.variant_ids}:
            if uow.get(ProductVariant, variant_id) is None:
                raise NotFoundError("Variant", str(variant_id))
        for row in data.packaging:
            option = uow.get(SupplierPackagingOption, row.option_id)
            if option is None:
                raise NotFoundError("Packaging option", str(row.option_id))
            if option.capability in KITTING:
                raise ApplicationError(
                    "invalid_packaging",
                    "Assembly is set by the assembling supplier, not sold as packaging.",
                    status_code=422,
                )
        for name in _PLAIN:
            setattr(bundle, name, getattr(data, name))
        bundle.items = [
            BundleItem(
                position=position,
                label=item.label,
                quantity=item.quantity,
                variants=[BundleVariant(variant_id=v) for v in item.variant_ids],
            )
            for position, item in enumerate(data.items)
        ]
        # Kept rows keep their id: carts refer to it.
        rows = {row.option_id: row for row in bundle.packaging}
        kept = []
        for wanted in data.packaging:
            packaging = rows.get(wanted.option_id) or BundlePackaging(option_id=wanted.option_id)
            packaging.label = wanted.label
            packaging.price = wanted.price
            packaging.included = wanted.included
            kept.append(packaging)
        bundle.packaging = kept

    @staticmethod
    def _bundle(uow: UnitOfWork, bundle_id: int) -> Bundle:
        bundle = uow.get(Bundle, bundle_id)
        if bundle is None:
            raise NotFoundError("Bundle", str(bundle_id))
        return bundle

    @staticmethod
    def _supplier(uow: UnitOfWork, supplier_id: int) -> Supplier:
        supplier = uow.get(Supplier, supplier_id)
        if supplier is None:
            raise NotFoundError("Supplier", str(supplier_id))
        return supplier


def _plain(value: object) -> object:
    return str(value) if isinstance(value, Decimal) else value


def _option_view(option: SupplierPackagingOption) -> dict[str, object]:
    names = (
        "id",
        "supplier_id",
        "capability",
        "status",
        "source_url",
        "evidence",
        "minimum_quantity",
        "unit_price",
        "setup_fee",
        "currency",
        "production_days",
        "dimensions",
        "materials",
        "colors",
        "destination_countries",
        "product_types",
        "api_supported",
        "instructions",
    )
    return {name: _plain(getattr(option, name)) for name in names} | {
        "verified_on": option.verified_on.isoformat()
    }


def _mentions(uow: UnitOfWork, bundle: Bundle, search: str) -> bool:
    texts = [bundle.title, bundle.description, bundle.title_en, bundle.description_en]
    for item in bundle.items:
        texts.append(item.label)
        for row in item.variants:
            variant = sellable_variant(uow, row.variant_id)
            if variant:
                product = variant.product
                texts += [product.title, product.title_en, product.brand.name]
                texts += [product.category.name, category_name_en(product.category)]
    return matches(terms(search), *texts)


def _public(uow: UnitOfWork, bundle: Bundle, currency: str) -> dict[str, object]:
    """What a shopper may know. Supplier identities stay private."""

    cheapest: list[int] = []
    items = []
    for item in bundle.items:
        choices = []
        for row in item.variants:
            variant = sellable_variant(uow, row.variant_id)
            if variant is None:
                continue
            line = Line(variant, item.quantity)
            images = [i.url for i in variant.product.images if i.kind == "IMAGE"]
            choices.append(
                {
                    "variant_id": variant.id,
                    "title": variant.product.title,
                    "title_en": variant.product.title_en,
                    "name": variant.name,
                    "name_en": english(variant.product, variant.name),
                    "options_en": options_en(variant),
                    "slug": variant.product.slug,
                    # What the shop's option picker asks about.
                    "texture": variant.texture,
                    "length_inches": variant.length_inches,
                    "color": variant.color,
                    "volume_ml": volume_text(variant),
                    "attributes": dict(variant.attributes or {}),
                    "image_url": images[0] if images else None,
                    "separate_price": str(worth(uow, [line], currency)[0]),
                    "in_stock": in_stock(uow, bundle, [line], 1),
                }
            )
        if choices:
            cheapest.append(
                int(
                    str(min(choices, key=lambda c: Decimal(str(c["separate_price"])))["variant_id"])
                )
            )
        items.append({"label": item.label, "quantity": item.quantity, "choices": choices})
    lines = chosen_lines(uow, bundle, cheapest) if bundle.items else None
    price = separate = None
    if lines:
        price = bundle_price(uow, bundle, lines, currency)
        separate = sum(worth(uow, lines, currency), Decimal("0.00"))
    rate = require_rate(uow, bundle.currency, currency)
    physical = bundle.assembly_supplier_id is not None
    return {
        "id": bundle.id,
        "title": bundle.title,
        "title_en": bundle.title_en,
        "slug": bundle.slug,
        "description": bundle.description,
        "description_en": bundle.description_en,
        "image_url": bundle.image_url,
        "bundle_type": bundle.bundle_type.value,
        "physical": physical,
        "currency": currency,
        # With choices, the price shown is the lowest one; the cart computes the exact price.
        "price": str(price) if price is not None else None,
        "separate_price": str(separate) if separate is not None else None,
        "price_varies": bundle.pricing is BundlePricing.PERCENT_OFF
        and any(len(i.variants) > 1 for i in bundle.items),
        "discount_percent": str(bundle.discount_percent)
        if bundle.pricing is BundlePricing.PERCENT_OFF
        else None,
        "max_parcels": 1 if physical else _max_parcels(uow, bundle),
        "destinations": bundle.destination_countries,
        "in_stock": lines is not None and in_stock(uow, bundle, lines, 1),
        "items": items,
        "packaging": [
            {
                "id": row.id,
                "label": row.label,
                "price": str(convert(row.price, rate)),
                "included": row.included,
                "card": row.option.capability in CARDS,
                "covers": covered_titles(uow, bundle, lines or [], row),
                "covers_en": covered_titles(uow, bundle, lines or [], row, english=True),
            }
            for row in bundle.packaging
        ],
    }


def _max_parcels(uow: UnitOfWork, bundle: Bundle) -> int:
    """At most one parcel group per supplier that could ship something, and per item."""

    suppliers = {
        o.supplier_product.supplier_id
        for item in bundle.items
        for v in item.variants
        for o in ranked_offers(uow, v.variant_id)
    }
    return max(1, min(len(suppliers), len(bundle.items)))


def covered_titles(
    uow: UnitOfWork,
    bundle: Bundle,
    lines: Sequence[Line],
    row: BundlePackaging,
    english: bool = False,
) -> list[str]:
    """The components this packaging can hold: only those its supplier ships."""

    return [
        (english and line.variant.product.title_en) or line.variant.product.title
        for line in lines
        if ranked_offers(uow, line.variant.id, None, row.option.supplier_id)
    ]
