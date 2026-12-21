"""Supplier records and verification, brand types and resale authorizations."""

from app.cli import seed_fragrance, seed_hair, seed_jewelry, seed_makeup, seed_packaging
from app.infrastructure.persistence.models.catalog import Brand
from app.infrastructure.persistence.models.suppliers import Supplier, SupplierProfile


def call(shop, method: str, path: str, payload: dict | None = None, headers=None):
    return shop.client.open(
        f"/api/v1/admin{path}",
        method=method,
        json=payload,
        headers=shop.headers if headers is None else headers,
    )


def test_the_record_keeps_only_what_is_known(shop):
    supplier = shop.supplier()
    card = call(shop, "GET", f"/suppliers/{supplier}/status").json
    assert card["profile"] is None and card["verification"] == "NOT_VERIFIED"
    assert card["jewelry"] and not card["cosmetics"]

    facts = {
        "website": "https://example.com",
        "country": "CA",
        "delivery_countries": ["CA", "US"],
        "product_types": ["FRAGRANCE"],
        "read_on": "2026-12-01",
    }
    assert call(shop, "PUT", f"/suppliers/{supplier}/profile", facts).status_code == 204
    card = call(shop, "GET", f"/suppliers/{supplier}/status").json
    assert {k: card["profile"][k] for k in facts} == facts
    assert card["profile"]["api_docs_url"] == "" and card["profile"]["handling_time"] == ""
    # The compliance records of a perfume supplier become reachable.
    assert card["cosmetics"] and not card["jewelry"]

    for wrong in (
        {"website": "javascript:alert(1)"},
        {"country": "Canada"},
        {"delivery_countries": ["Canada"]},
        {"read_on": "2999-01-01"},
    ):
        assert call(shop, "PUT", f"/suppliers/{supplier}/profile", wrong).status_code == 422
    assert call(shop, "PUT", f"/suppliers/{supplier}/profile", {}, headers={}).status_code == 401
    assert call(shop, "PUT", "/suppliers/999/profile", {}).status_code == 404


def test_an_approval_needs_evidence_and_an_api_its_documentation(shop):
    supplier = shop.supplier()
    path = f"/suppliers/{supplier}/review"
    for status in ("VERIFIED", "API_AVAILABLE", "MANUAL_INTEGRATION"):
        assert call(shop, "PUT", path, {"status": status}).status_code == 422

    claimed = {"status": "API_AVAILABLE", "evidence": "email-2026-12-01.pdf"}
    assert call(shop, "PUT", path, claimed).json["code"] == "api_docs_required"
    docs = {"api_docs_url": "https://example.com/docs"}
    call(shop, "PUT", f"/suppliers/{supplier}/profile", docs)
    assert call(shop, "PUT", path, claimed).status_code == 200
    # The documentation cannot disappear while the API is declared available.
    removed = call(shop, "PUT", f"/suppliers/{supplier}/profile", {})
    assert removed.json["code"] == "api_docs_required"


def test_a_rejected_supplier_stops_selling_and_stays_off(shop):
    supplier = shop.supplier()
    product = shop.product(shop.brand())
    shop.offer(product, supplier)
    assert shop.publish(product).status_code == 204

    answer = call(shop, "PUT", f"/suppliers/{supplier}/review", {"status": "REJECTED"})
    assert answer.json["withdrawn_product_ids"] == [product]
    enabled = call(shop, "PATCH", f"/suppliers/{supplier}", {"is_active": True})
    assert enabled.json["code"] == "supplier_blocked"

    call(shop, "PUT", f"/suppliers/{supplier}/review", {"status": "UNDER_REVIEW"})
    assert call(shop, "PATCH", f"/suppliers/{supplier}", {"is_active": True}).status_code == 200


def test_a_perfume_needs_a_verified_supplier(shop):
    supplier = shop.supplier("parfumeur")
    product = shop.post(
        "/products",
        {
            "brand_id": shop.brand(),
            "category_id": shop.post("/categories", {"name": "Parfums", "slug": "parfums"}),
            "title": "Parfum de test",
            "slug": "parfum-de-test",
            "product_type": "FRAGRANCE",
            "variants": [{"sku": "PT", "name": "50 ml", "price": "80.00", "currency": "CAD"}],
        },
    )
    shop.offer(product, supplier)
    gap = "The perfume supplier parfumeur is not verified."

    def violations() -> list[str]:
        return call(shop, "GET", f"/products/{product}").json["publication_violations"]

    assert gap in violations()
    approved = {"status": "MANUAL_INTEGRATION", "evidence": "contrat.pdf"}
    call(shop, "PUT", f"/suppliers/{supplier}/review", approved)
    assert gap not in violations()


def test_a_brand_is_created_with_its_supplier_and_authorizations_to_verify(shop):
    supplier = shop.supplier()
    payload = {
        "name": "Maison Test",
        "slug": "maison-test",
        "brand_type": "THIRD_PARTY_BRAND",
        "supplier_id": supplier,
        "countries": ["US", "CA"],
    }
    brand = shop.post("/brands", payload)
    listed = call(shop, "GET", "/brands").json
    authorizations = listed["items"][0]["authorizations"]
    assert [(a["country"], a["status"]) for a in authorizations] == [
        ("CA", "PENDING_VERIFICATION"),
        ("US", "PENDING_VERIFICATION"),
    ]
    assert listed["suppliers"] == [{"id": supplier, "name": "mock-a"}]

    product = shop.product(brand)
    shop.offer(product, supplier)
    assert shop.publish(product).status_code == 409
    review = {"status": "VERIFIED", "evidence_reference": "lettre.pdf"}
    call(shop, "PATCH", f"/authorizations/{authorizations[0]['id']}", review)
    assert shop.publish(product).status_code == 204

    assert call(shop, "GET", "/brands", headers={}).status_code == 401
    unknown = payload | {"slug": "autre", "name": "Autre", "supplier_id": 999}
    assert call(shop, "POST", "/brands", unknown).status_code == 404


def test_correcting_a_brand_declared_as_ours_withdraws_its_products(shop):
    brand = shop.brand()
    product = shop.product(brand)
    shop.offer(product, shop.supplier())
    assert shop.publish(product).status_code == 204
    answer = call(shop, "PATCH", f"/brands/{brand}", {"brand_type": "THIRD_PARTY_BRAND"})
    assert answer.json["withdrawn_product_ids"] == [product]


def test_perfume_suppliers_start_disabled_unverified_and_are_not_overwritten(app):
    database = app.extensions["container"].database
    with database.session() as session:
        seed_fragrance(session)
    with database.session() as session:
        session.query(SupplierProfile).first().notes = "Appelé le 18 décembre."
    with database.session() as session:
        seed_fragrance(session)
    with database.session() as session:
        profiles = session.query(SupplierProfile).order_by(SupplierProfile.id).all()
        assert len(profiles) == 6 and profiles[0].notes == "Appelé le 18 décembre."
        assert {p.status.value for p in profiles} == {"NOT_VERIFIED"}
        assert all(p.delivery_countries == [] for p in profiles)  # none of them states it
        assert not any(s.is_active for s in session.query(Supplier))
        assert session.query(Brand).count() == 0


def test_seeds_say_what_each_supplier_sells_whatever_their_order(app):
    database = app.extensions["container"].database
    with database.session() as session:
        seed_makeup(session)
        seed_jewelry(session)
    with database.session() as session:
        seed_fragrance(session)  # also describes Jubilee, already made by the makeup seed
    with database.session() as session:
        sells = {
            supplier.code: types
            for supplier, types in session.query(Supplier, SupplierProfile.product_types).join(
                SupplierProfile, SupplierProfile.supplier_id == Supplier.id
            )
        }
        jubilee = (
            session.query(SupplierProfile).join(Supplier).filter(Supplier.code == "jubilee").one()
        )
    assert sells["mynsu"] == sells["branvas"] == ["JEWELRY"]
    assert sells["jubilee"] == sells["cosmeticwholesale"] == ["MAKEUP"]
    assert sells["dropfragrance"] == ["FRAGRANCE"] and sells["cjdropshipping"] == []
    assert jubilee.notes.startswith("Aucune API publique")  # its perfume facts were added too
    with database.session() as session:
        seed_packaging(session)
    cards = {c["code"]: c for c in app.extensions["container"].supplier_sync_service.overview()}
    assert {"capability": "BRANDED_GIFT_BOX", "status": "ADVERTISED"} in cards["mynsu"]["branding"]
    assert cards["cosmeticwholesale"]["branding"] == []
    assert cards["mynsu"]["website"] == "https://mynsujewelry.com/"


def test_hair_suppliers_say_what_they_sell_and_what_they_make_to_our_brand(app):
    database = app.extensions["container"].database
    with database.session() as session:
        seed_hair(session)
        seed_hair(session)  # twice: nothing is added again
    cards = {c["code"]: c for c in app.extensions["container"].supplier_sync_service.overview()}
    hair = [c for c in cards.values() if "HUMAN_HAIR" in c["product_types"]]
    assert len(hair) == 5 and not any(c["is_active"] for c in hair)
    assert {c["verification"] for c in hair} == {"NOT_VERIFIED"}
    assert cards["jazzwigs"]["website"] == "https://jazzwigs.com/"
    assert (
        cards["jazzwigs"]["delivery_countries"],
        cards["dropshipbeauty"]["delivery_countries"],
    ) == (
        ["CA", "US"],
        ["US"],
    )
    gifts = {b["capability"] for b in cards["helenehair"]["branding"]}
    assert {"BRANDED_GIFT_BOX", "BLIND_DROPSHIPPING"} <= gifts
    assert cards["newtimeshair"]["branding"] == []
