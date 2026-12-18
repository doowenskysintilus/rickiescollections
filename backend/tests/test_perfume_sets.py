"""Phase 6: perfume sets, with each perfume's transport and the assembler's stated terms."""

from tests.test_bundles import api, sets  # noqa: F401
from tests.test_checkout import checkout, stripe  # noqa: F401
from tests.test_shipping import APPROVAL, items, on_sale, review


def approve(sets, product: int) -> None:  # noqa: F811
    (item,) = items(sets.shop, product)
    assert review(sets.shop, item["supplier_product_id"], APPROVAL).status_code == 200
    on_sale(sets.app, product)  # the cosmetic file has its own tests


def test_a_physical_perfume_set_needs_transport_and_stated_assembly_terms(sets):  # noqa: F811
    supplier = sets.shop.supplier()
    perfume, _ = sets.article(supplier, "parfum", kind="FRAGRANCE")
    _, lotion = sets.article(supplier, "lotion")
    perfume_variant = sets.shop.variant_id(perfume)
    kit = {"unit_price": "2.00", "product_types": ["FRAGRANCE", "HUMAN_HAIR"]}
    sets.packaging(supplier, "KIT_ASSEMBLY", **kit)
    bundle = sets.bundle(
        [perfume_variant, lotion],
        active=False,
        bundle_type="SINGLE_SUPPLIER_PHYSICAL_BUNDLE",
        assembly_supplier_id=supplier,
    )

    gaps = sets.gaps(bundle)
    assert "n'est pas livré par le fournisseur assembleur vers : CA" in gaps  # transport first
    assert "Quantité minimale" in gaps and "Délai de préparation" in gaps

    approve(sets, perfume)
    sets.packaging(supplier, "KIT_ASSEMBLY", **kit, minimum_quantity=3, production_days=2)
    gaps = sets.gaps(bundle)
    assert "exige 3 coffrets" in gaps and "livré" not in gaps
    sets.activate(bundle, 409)

    sets.packaging(supplier, "KIT_ASSEMBLY", **kit, minimum_quantity=1, production_days=2)
    assert sets.gaps(bundle) == ""
    sets.activate(bundle)


def test_hair_sets_keep_their_rules(sets):  # noqa: F811
    supplier = sets.shop.supplier()
    first, second = (sets.article(supplier, slug)[1] for slug in ("perruque", "peigne"))
    sets.packaging(supplier, "KIT_ASSEMBLY", unit_price="2.00")
    bundle = sets.bundle(
        [first, second],
        active=False,
        bundle_type="SINGLE_SUPPLIER_PHYSICAL_BUNDLE",
        assembly_supplier_id=supplier,
    )
    assert sets.gaps(bundle) == ""  # no minimum or lead time asked outside perfumes


def test_a_virtual_perfume_set_follows_each_perfumes_approved_places(sets, stripe):  # noqa: F811
    perfume, _ = sets.article(sets.shop.supplier(), "parfum", kind="FRAGRANCE")
    _, comb = sets.article(sets.shop.supplier("mock-b"), "peigne")
    bundle = sets.bundle(
        [sets.shop.variant_id(perfume), comb],
        active=False,
        bundle_type="MULTI_SUPPLIER_VIRTUAL_BUNDLE",
    )
    assert "n'est pas livré vers : CA" in sets.gaps(bundle)
    sets.activate(bundle, 409)

    approve(sets, perfume)
    sets.activate(bundle)
    sets.put_in_cart(bundle)
    far = checkout(sets.shop, region="NU", key="key-set-nunavut")
    assert far.status_code == 409 and far.json["code"] == "destination_not_supported"
    assert not stripe.sessions  # nothing charged
    assert checkout(sets.shop, key="key-set-quebec").status_code == 201
