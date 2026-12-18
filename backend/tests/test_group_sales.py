"""Sales by percentage on a family, a category, a brand or a product type."""

from decimal import Decimal

from app.domain.services.sale import discounted, max_discount, percent_off


def test_the_largest_discount_still_pays_supplier_fees_and_seller():
    fees = Decimal("0.029"), Decimal("0.30")
    # floor = (60 + 0.30) / (1 - 0.029 - 0.10) = 69.24; 1 - 69.24 / 199 = 65.206 % -> down
    assert max_discount(Decimal("199.00"), Decimal("60.00"), *fees, Decimal("0.10")) == Decimal(
        "65.20"
    )
    assert max_discount(Decimal("50.00"), Decimal("60.00"), *fees, Decimal("0.10")) == 0
    assert max_discount(Decimal("50.00"), Decimal("1.00"), *fees, Decimal("0.99")) == 0
    # Keeping 10 % for the shop: floor = 60.30 / 0.771 = 78.22 -> 60.69 %
    kept = max_discount(
        Decimal("199.00"), Decimal("60.00"), *fees, Decimal("0.10"), Decimal("0.10")
    )
    assert kept == Decimal("60.69")


def test_a_percentage_gives_a_price_to_the_cent_or_nothing():
    assert discounted(Decimal("24.00"), Decimal("18.75")) == Decimal("19.50")
    assert discounted(Decimal("99.99"), Decimal("20")) == Decimal("79.99")
    assert discounted(Decimal("0.01"), Decimal("50")) is None  # nothing below a cent
    assert discounted(Decimal("0.05"), Decimal("1")) is None  # rounds back to the price
    assert percent_off(Decimal("100.00"), Decimal("75.00")) == Decimal("25.00")


class Catalog:
    """Two families: hair (with a sub-category) and jewelry, from two brands."""

    def __init__(self, client, shop) -> None:
        self.client, self.shop = client, shop
        self.hair = shop.post("/categories", {"name": "Cheveux", "slug": "cheveux"})
        self.wigs = shop.post(
            "/categories", {"name": "Perruques", "slug": "perruques", "parent_id": self.hair}
        )
        self.jewelry = shop.post("/categories", {"name": "Bijoux", "slug": "bijoux"})
        self.house, self.other = shop.brand(), shop.brand(slug="other")
        self.products: dict[str, int] = {}
        self.ids = {
            "wig": self.product("wig", self.wigs, self.house, "HUMAN_HAIR", "100.00"),
            "oil": self.product("oil", self.hair, self.other, "HAIRCARE", "20.00"),
            "ring": self.product("ring", self.jewelry, self.house, "JEWELRY", "50.00"),
        }

    def product(self, slug, category, brand, kind, price) -> int:
        product = self.shop.post(
            "/products",
            {
                "brand_id": brand,
                "category_id": category,
                "title": slug,
                "slug": slug,
                "product_type": kind,
                "variants": [{"sku": slug, "name": "Unique", "price": price, "currency": "CAD"}],
            },
        )
        self.products[slug] = product
        return self.shop.variant_id(product)

    def sale(self, target: str, percent: str = "25", status: int = 200):
        response = self.client.put(
            "/api/v1/admin/sales/group",
            json={"target": target, "percent": percent},
            headers=self.shop.headers,
        )
        assert response.status_code == status, response.json
        return response.json

    def clear(self, target: str):
        return self.client.post(
            "/api/v1/admin/sales/group/clear", json={"target": target}, headers=self.shop.headers
        ).json

    def prices(self) -> dict[str, str | None]:
        rows = self.client.get("/api/v1/admin/articles", headers=self.shop.headers).json["items"]
        by_id = {row["variant_id"]: row["sale_price"] for row in rows}
        return {name: by_id[variant] for name, variant in self.ids.items()}


def test_a_family_takes_in_its_sub_categories(client, shop):
    catalog = Catalog(client, shop)
    assert catalog.sale(f"category:{catalog.hair}") == {"applied": 2, "skipped": 0}
    assert catalog.prices() == {"wig": "75.00", "oil": "15.00", "ring": None}

    assert catalog.clear(f"category:{catalog.wigs}") == {"cleared": 1}
    assert catalog.prices() == {"wig": None, "oil": "15.00", "ring": None}


def test_brands_types_and_the_whole_shop(client, shop):
    catalog = Catalog(client, shop)
    catalog.sale(f"brand:{catalog.house}", "10")
    assert catalog.prices() == {"wig": "90.00", "oil": None, "ring": "45.00"}
    catalog.sale("type:JEWELRY", "50")
    assert catalog.prices()["ring"] == "25.00"
    assert catalog.clear("all") == {"cleared": 2}
    assert catalog.sale("all", "20")["applied"] == 3
    assert catalog.prices() == {"wig": "80.00", "oil": "16.00", "ring": "40.00"}


def test_bad_groups_are_refused(client, shop, admin):
    catalog = Catalog(client, shop)
    catalog.sale("category:999", status=404)
    catalog.sale("everything", status=422)
    catalog.sale("all", "100", status=422)
    customer = client.put(
        "/api/v1/admin/sales/group", json={"target": "all", "percent": "10"}, headers={}
    )
    assert customer.status_code == 401


def test_no_discount_may_sell_below_cost(client, shop):
    catalog = Catalog(client, shop)
    shop.offer(catalog.products["wig"], shop.supplier(), cost="40.00")  # wig sells 100.00

    listing = client.get("/api/v1/admin/articles", headers=shop.headers).json
    assert listing["commission_percent"] == "10.00"
    rows = {row["variant_id"]: row for row in listing["items"]}
    wig_row = rows[catalog.ids["wig"]]
    # floor = 40.30 / (1 - 0.029 - 0.10 - 0.10) = 52.27 -> at most 47.73 % off
    assert (wig_row["cost"], wig_row["max_percent"]) == ("40.00", "47.73")
    assert rows[catalog.ids["oil"]]["max_percent"] is None  # no supplier: cost unknown
    assert wig_row["category_ids"] == [catalog.wigs, catalog.hair]

    def put(percent: str):
        return client.put(
            f"/api/v1/admin/variants/{catalog.ids['wig']}/sale",
            json={"percent": percent},
            headers=shop.headers,
        )

    refused = put("47.74")
    assert refused.status_code == 422 and refused.json["code"] == "sale_below_margin"
    assert put("47.73").status_code in (200, 204)

    # One losing article blocks the whole group, and nothing is changed.
    catalog.clear("all")
    catalog.sale("all", "60", status=422)
    assert catalog.prices() == {"wig": None, "oil": None, "ring": None}
    assert catalog.sale("all", "45")["applied"] == 3


def test_a_new_regular_price_keeps_the_percentage(client, shop):
    catalog = Catalog(client, shop)
    catalog.sale(f"category:{catalog.wigs}", "25")

    def edit(price: str) -> None:
        response = client.patch(
            f"/api/v1/admin/variants/{catalog.ids['wig']}",
            json={"name": "Unique", "price": price},
            headers=shop.headers,
        )
        assert response.status_code in (200, 204), response.json

    edit("80.00")
    assert catalog.prices()["wig"] == "60.00"  # still 25 % off, not 75.00 above the price
    edit("0.01")
    assert catalog.prices()["wig"] is None  # no discount fits: the sale ends
