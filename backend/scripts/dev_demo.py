"""Local preview only: SQLite database with fictitious own-brand products.

Run from backend/:  python -m scripts.dev_demo [--keep]
The database (data/demo.db) is recreated on every start, unless --keep is given: then products,
photos and passwords entered earlier survive. Never use in production.
"""

import json
import os
import secrets
import sys
from decimal import Decimal
from pathlib import Path

from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from sqlalchemy import select

BACKEND = Path(__file__).resolve().parents[1]
DATABASE = BACKEND / "data" / "demo.db"
STOREFRONT = "http://127.0.0.1:3000"
CREDENTIALS = BACKEND / "data" / "demo_credentials.txt"

KEEP = "--keep" in sys.argv
KEYS = BACKEND / "data" / "demo_keys.json"  # git-ignored with the rest of data/
if KEEP and KEYS.exists():
    keys = json.loads(KEYS.read_text(encoding="utf-8"))
else:
    keys = {
        "SECRET_KEY": secrets.token_hex(32),
        "JWT_SECRET_KEY": secrets.token_hex(32),
        "CREDENTIAL_ENCRYPTION_KEY": Fernet.generate_key().decode(),
    }
    KEYS.parent.mkdir(exist_ok=True)
    KEYS.write_text(json.dumps(keys), encoding="utf-8")

os.environ.update(
    keys,
    MEDIA_ROOT=str(BACKEND / "data" / "media"),
    SITE_URL="http://127.0.0.1:3000",
    APP_ENV="development",
    APP_DEBUG="false",
    DATABASE_URL=f"sqlite:///{DATABASE.as_posix()}",
    REDIS_URL="redis://127.0.0.1:6379/0",
    RATE_LIMIT_ENABLED="false",
    COOKIE_SECURE="false",
    LOG_JSON="false",
    TRUSTED_HOSTS="127.0.0.1,localhost",
)

from app.application.dto import catalog as dto  # noqa: E402
from app.application.dto.commerce import SaleInput, SellerRegistration  # noqa: E402
from app.application.dto.suppliers import ManualProducts  # noqa: E402
from app.cli import (  # noqa: E402
    create_admin_user,
    seed_fashion,
    seed_fragrance,
    seed_hair,
    seed_jewelry,
    seed_makeup,
    seed_packaging,
    seed_rbac,
)
from app.core.application import create_app  # noqa: E402
from app.domain.value_objects.statuses import OrderStatus, PaymentStatus  # noqa: E402
from app.infrastructure.persistence.models.catalog import Product  # noqa: E402
from app.infrastructure.persistence.models.commerce import Order, OrderItem  # noqa: E402
from app.infrastructure.persistence.models.identity import User  # noqa: E402
from app.infrastructure.persistence.models.payments import Payment  # noqa: E402
from app.infrastructure.persistence.models.suppliers import Supplier, SupplierOffer  # noqa: E402
from scripts.demo_english import ENGLISH, english_description  # noqa: E402

PRODUCTS = (
    (
        "perruque-lace-soie",
        "Perruque lace front Soie",
        "Perruques",
        "HUMAN_HAIR",
        "lisse",
        18,
        "249.00",
        "95.00",
    ),
    (
        "meches-ondulees",
        "Mèches ondulées naturelles",
        "Mèches",
        "HUMAN_HAIR",
        "ondulée",
        22,
        "129.00",
        "48.00",
    ),
    (
        "perruque-boucles-nuit",
        "Perruque bouclée Nuit",
        "Perruques",
        "SYNTHETIC_HAIR",
        "bouclée",
        14,
        "89.00",
        "30.00",
    ),
    ("huile-eclat", "Huile capillaire Éclat", "Soins", "HAIRCARE", None, None, "24.00", "7.00"),
)


def translate(session) -> None:
    for product in session.scalars(select(Product).where(Product.title_en.is_(None))):
        if product.title in ENGLISH:
            product.title_en = ENGLISH[product.title][0]
            product.description_en = english_description(product.title, product.description)


def seed(app) -> None:
    services = app.extensions["container"]
    with services.database.session() as session:
        password = secrets.token_urlsafe(18)
        create_admin_user(session, "admin@example.com", password)
    # data/ is git-ignored; a new password is generated on every start.
    client_password = secrets.token_urlsafe(18)
    services.auth_service.register_customer("client@example.com", client_password, "Client", "Démo")
    seller_password = secrets.token_urlsafe(18)
    services.auth_service.register_customer("vendeur@example.com", seller_password, "Nadia", "Démo")
    CREDENTIALS.write_text(
        f"Administrateur\n  courriel : admin@example.com\n  mot de passe : {password}\n"
        f"Client\n  courriel : client@example.com\n  mot de passe : {client_password}\n"
        "Vendeur (lien : http://nadia.localhost:3000)\n"
        f"  courriel : vendeur@example.com\n  mot de passe : {seller_password}\n",
        encoding="utf-8",
    )
    with services.database.session() as session:
        actor = session.scalar(select(User.id))
        seller = session.scalar(select(User.id).where(User.email == "vendeur@example.com"))
    services.seller_service.register(
        seller, SellerRegistration(slug="nadia", display_name="Chez Nadia")
    )

    brand = services.brand_service.create(
        dto.BrandInput(
            name="Rickie Collection",
            slug="rickie-collection",
            brand_type="OWN_BRAND",
            description="Notre marque maison (données de démonstration).",
        ),
        actor,
    )
    supplier = services.supplier_service.create(
        dto.SupplierInput(name="Fournisseur démo", code="demo", adapter_key="mock"), actor
    )
    for base, quote, rate in (("CAD", "USD", "0.73"), ("USD", "CAD", "1.37")):
        services.pricing_service.record_rate(
            dto.ExchangeRateInput(
                base_currency=base, quote_currency=quote, rate=Decimal(rate), source="demo"
            ),
            actor,
        )

    categories: dict[str, int] = {}
    for slug, title, category, kind, texture, length, price, cost in PRODUCTS:
        if category not in categories:
            categories[category] = services.catalog_service.create_category(
                dto.CategoryInput(name=category, slug=f"categorie-{len(categories) + 1}"), actor
            )
        product = services.catalog_service.create_product(
            dto.ProductInput(
                brand_id=brand,
                category_id=categories[category],
                title=title,
                title_en=ENGLISH[title][0],
                description_en=ENGLISH[title][1],
                slug=slug,
                product_type=kind,
                description="Produit fictif servant à prévisualiser la boutique.",
                variants=[
                    dto.VariantInput(
                        sku=f"DEMO-{slug}",
                        name=f"{length} pouces" if length else "100 ml",
                        price=price,
                        currency="CAD",
                        texture=texture,
                        length_inches=length,
                    )
                ],
                images=[dto.ImageInput(url=f"{STOREFRONT}/demo/{slug}.svg", alt_text=title)],
            ),
            actor,
        )
        variant = services.catalog_service.admin_view(product)["variants"][0]["id"]
        services.supplier_service.add_offer(
            variant,
            dto.OfferInput(
                supplier_id=supplier,
                supplier_sku=slug,
                cost=cost,
                currency="CAD",
                stock_quantity=10,
                destination_countries=["CA", "US"],
            ),
            actor,
        )
        services.catalog_service.publish(product, actor)
        if slug == "meches-ondulees":
            services.sale_service.set_sale(variant, SaleInput(percent="20"), actor)
    seed_jewelry_demo(services, actor)
    with services.database.session() as session:
        seed_packaging(session)
        seed_makeup(session)  # categories and suppliers only: no fictitious cosmetic is sold
        seed_fragrance(session)
        seed_fashion(session)  # categories only: no fictitious garment or brand is sold
        seed_hair(session)  # real suppliers, disabled: nothing is ordered from them


def seed_jewelry_demo(services, actor: int) -> None:
    """Fictitious jewelry items, left unverified, and one paid order to look at."""

    with services.database.session() as session:
        seed_jewelry(session)
    with services.database.session() as session:
        supplier = session.scalar(select(Supplier.id).where(Supplier.code == "merryshine"))
    services.supplier_sync_service.add_manual_products(
        supplier,
        ManualProducts(
            items=[
                {
                    "sku": f"DEMO-BAGUE-{size}",
                    "product_id": "demo-bague",
                    "title": "Bague de démonstration en acier",
                    "option_label": f"US {size}",
                    "cost": "4.00",
                    "currency": "USD",
                    "material_claim": "316L (annoncé, non vérifié)",
                }
                for size in (6, 7)
            ]
        ),
        actor,
    )
    with services.database.session() as session:
        client = session.scalar(select(User).where(User.email == "client@example.com"))
        offer = session.scalar(select(SupplierOffer).order_by(SupplierOffer.id))
        price = Decimal("249.00")
        order = Order(
            number="DEMO-1",
            customer_id=client.customer.id,
            status=OrderStatus.PAID,
            currency="CAD",
            subtotal=price,
            total=price,
            shipping_address={
                "name": "Client Démo",
                "address1": "1 rue Exemple",
                "city": "Montréal",
                "country": "CA",
            },
            idempotency_key="demo-1",
            items=[
                OrderItem(
                    variant_id=offer.variant_id,
                    offer_id=offer.id,
                    sku="DEMO-perruque-lace-soie",
                    title="Perruque lace front Soie",
                    quantity=1,
                    unit_price=price,
                    unit_cost=offer.cost,
                    cost_currency=offer.currency,
                )
            ],
        )
        session.add(order)
        session.flush()
        session.add(
            Payment(
                order_id=order.id,
                provider="demo",
                provider_payment_id="demo-1",
                status=PaymentStatus.SUCCEEDED,
                amount=price,
                currency="CAD",
            )
        )
        order_id = order.id
    services.fulfillment_service.dispatch(order_id)


def write_images() -> None:
    folder = BACKEND.parent / "frontend" / "public" / "demo"
    folder.mkdir(parents=True, exist_ok=True)
    for slug, title, *_ in PRODUCTS:
        (folder / f"{slug}.svg").write_text(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 500">'
            '<rect width="400" height="500" fill="#efe7da"/>'
            '<path d="M120 380C90 250 130 110 205 110s115 130 80 270c-20-60-15-150-75-170'
            '-65 20-55 100-90 170z" fill="#2b211c"/>'
            '<text x="200" y="440" text-anchor="middle" font-family="Georgia" font-size="20" '
            f'fill="#14110f">{title}</text>'
            '<text x="200" y="470" text-anchor="middle" font-family="Georgia" font-size="13" '
            'fill="#8a7a5c">IMAGE DE DÉMONSTRATION</text></svg>',
            encoding="utf-8",
        )


def main() -> None:
    DATABASE.parent.mkdir(exist_ok=True)
    fresh = not (KEEP and DATABASE.exists())
    if fresh:
        DATABASE.unlink(missing_ok=True)
    config = Config()
    config.set_main_option("script_location", str(BACKEND / "migrations"))
    command.upgrade(config, "head")
    app = create_app()
    if fresh:
        seed(app)
        write_images()
    else:  # a kept database still gets the permissions, categories and collections added since
        with app.extensions["container"].database.session() as session:
            seed_rbac(session)
            seed_fashion(session)
            seed_hair(session)
    with app.extensions["container"].database.session() as session:
        translate(session)
    app.extensions["container"].photo_search_service.index_missing()
    app.run(host="127.0.0.1", port=5077)


if __name__ == "__main__":
    main()
