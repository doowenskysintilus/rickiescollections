"""Operator commands: seed roles and create the first administrator."""

from collections.abc import Callable, Mapping
from datetime import date
from decimal import Decimal
from pathlib import Path

import click
from flask import Flask
from sqlalchemy import select
from sqlalchemy.orm import Session
from werkzeug.security import generate_password_hash

from app.domain.value_objects.statuses import (
    CollectionKind,
    PackagingCapability,
    PackagingStatus,
)
from app.infrastructure.persistence.columns import utcnow
from app.infrastructure.persistence.models.bundles import SupplierPackagingOption
from app.infrastructure.persistence.models.catalog import Category, Collection
from app.infrastructure.persistence.models.identity import Permission, Role, User
from app.infrastructure.persistence.models.suppliers import (
    Supplier,
    SupplierCredential,
    SupplierProfile,
    SupplierReturnPolicy,
)
from app.infrastructure.persistence.models.system import AuditLog
from app.infrastructure.security.credential_cipher import CredentialCipher
from app.infrastructure.storage.backup import dump, restore

PERMISSIONS = {
    "catalog.write": "Create and edit brands, categories and products",
    "catalog.publish": "Publish and archive products",
    "brands.authorize": "Verify third-party brand authorizations",
    "suppliers.manage": "Manage suppliers and offers",
    "suppliers.credentials": "Set supplier API credentials",
    "pricing.manage": "Manage exchange rates and pricing",
    "users.manage": "Manage accounts and roles",
    "sellers.manage": "Manage sellers, their classes and gifts",
    "orders.manage": "Follow supplier orders and decide returns",
    "quality.verify": "Review jewelry quality and cosmetic compliance evidence",
    "settings.manage": "Change shop settings: fees, margin, delivery, tax, payment methods",
}
ROLES = {
    "admin": tuple(PERMISSIONS),
    "catalog_manager": ("catalog.write", "catalog.publish", "pricing.manage"),
}


def seed_rbac(session: Session) -> dict[str, Role]:
    """Idempotent: safe to run on every deployment."""

    permissions = {p.code: p for p in session.scalars(select(Permission))}
    for code, description in PERMISSIONS.items():
        if code not in permissions:
            permissions[code] = Permission(code=code, description=description)
            session.add(permissions[code])
    roles = {r.name: r for r in session.scalars(select(Role))}
    for name, codes in ROLES.items():
        role = roles.get(name)
        if role is None:
            role = roles[name] = Role(name=name)
            session.add(role)
        role.permissions = [permissions[code] for code in codes]
    return roles


def create_admin_user(session: Session, email: str, password: str) -> None:
    if len(password) < 12:
        raise click.ClickException("The password must contain at least 12 characters.")
    email = email.lower()
    if session.scalar(select(User.id).where(User.email == email)):
        raise click.ClickException("A user with this email already exists.")
    roles = seed_rbac(session)
    session.add(
        User(
            email=email,
            password_hash=generate_password_hash(password),
            roles=[roles["admin"]],
            email_verified_at=utcnow(),  # typed by the operator
        )
    )


JEWELRY_CATEGORIES = {
    "acier-inoxydable": ("Acier inoxydable", "colliers bracelets bagues boucles pendentifs"),
    "argent-925": ("Argent sterling 925", "colliers bagues bracelets boucles pendentifs"),
    "autres-bijoux": ("Autres bijoux", ""),
}
_PIECES = {
    "colliers": "Colliers",
    "bracelets": "Bracelets",
    "bagues": "Bagues",
    "boucles": "Boucles d'oreilles",
    "pendentifs": "Pendentifs",
}
JEWELRY_SUPPLIERS = ("branvas", "merryshine", "mynsu")
# Official sites, from docs/suppliers/. Jubilee has no site of its own: its Shopify App Store page.
WEBSITES = {
    "beautydropshipping": "https://beauty-dropshipping.com/",
    "jubilee": "https://apps.shopify.com/jubilee",
    "branvas": "https://branvas.com/",
    "merryshine": "https://www.merryshinewholesale.com/",
    "mynsu": "https://mynsujewelry.com/",
    "cosmeticwholesale": "https://cosmeticwholesale.eu/",
}


MAKEUP_CATEGORIES = {
    "maquillage-teint": (
        "Teint",
        {
            "fond-de-teint": "Fond de teint",
            "correcteur": "Correcteur",
            "poudre": "Poudre",
            "blush": "Blush",
            "poudre-bronzante": "Poudre bronzante",
            "enlumineur": "Enlumineur",
            "base": "Base de teint",
            "spray-fixateur": "Spray fixateur",
        },
    ),
    "maquillage-yeux": (
        "Yeux",
        {
            "mascara": "Mascara",
            "eyeliner": "Eyeliner",
            "palettes": "Palettes de fards",
            "sourcils": "Sourcils",
            "faux-cils": "Faux cils",
        },
    ),
    "maquillage-levres": (
        "Lèvres",
        {
            "rouge-a-levres": "Rouge à lèvres",
            "gloss": "Gloss",
            "crayon": "Crayon à lèvres",
            "baume": "Baume à lèvres",
            "huile": "Huile à lèvres",
        },
    ),
    "maquillage-outils": (
        "Accessoires de maquillage",
        {
            "pinceaux": "Pinceaux",
            "eponges": "Éponges",
            "applicateurs": "Applicateurs",
            "miroirs": "Miroirs",
            "trousses": "Trousses",
        },
    ),
}
# code: display name. The adapter key is the code.
MAKEUP_SUPPLIERS = {
    "cosmeticwholesale": "Cosmetic Wholesale",
    "beautydropshipping": "Beauty Dropshipping",
    "jubilee": "Jubilee",  # no public API: manual mode
}


FRAGRANCE_CATEGORIES = {
    "parfums-femme": (
        "Parfums pour femmes",
        {
            "eau-de-parfum": "Eau de parfum",
            "eau-de-toilette": "Eau de toilette",
            "eau-de-cologne": "Eau de Cologne",
            "extrait": "Extrait de parfum",
            "floraux": "Parfums floraux",
            "fruites": "Parfums fruités",
            "orientaux": "Parfums orientaux",
            "gourmands": "Parfums gourmands",
            "boises": "Parfums boisés",
        },
    ),
    "parfums-homme": (
        "Parfums pour hommes",
        {
            "eau-de-parfum": "Eau de parfum",
            "eau-de-toilette": "Eau de toilette",
            "cologne": "Cologne",
            "boises": "Parfums boisés",
            "frais": "Parfums frais",
            "epices": "Parfums épicés",
            "orientaux": "Parfums orientaux",
        },
    ),
    "parfums-unisexe": (
        "Parfums unisexes",
        {
            "niche": "Parfums de niche",
            "orientaux": "Parfums orientaux",
            "artisanaux": "Parfums artisanaux",
            "premium": "Collections premium",
        },
    ),
    "brumes": (
        "Brumes et produits parfumés",
        {
            "body-mist": "Body mist",
            "hair-mist": "Hair mist",
            "corporelles": "Brumes corporelles",
            "sprays": "Sprays parfumés",
            "deodorants": "Déodorants parfumés",
        },
    ),
    "coffrets-parfum": (
        "Coffrets parfumés",
        {
            "femme": "Coffrets femme",
            "homme": "Coffrets homme",
            "unisexe": "Coffrets unisexes",
            "lotion": "Parfum et lotion corporelle",
            "gel-douche": "Parfum et gel douche",
            "miniature": "Parfum et miniature",
            "decouverte": "Coffrets découverte",
            "premium": "Cadeaux premium",
        },
    ),
    "parfums-marque-propre": (
        "Parfums de notre marque",
        {
            "flacons": "Flacons personnalisés",
            "etiquettes": "Étiquettes personnalisées",
            "emballages": "Emballages personnalisés",
            "exclusives": "Collections exclusives",
        },
    ),
}


def _categories(session: Session) -> Callable[[str, str, Category | None], Category]:
    categories = {c.slug: c for c in session.scalars(select(Category))}

    def category(slug: str, name: str, parent: Category | None) -> Category:
        if slug not in categories:
            categories[slug] = Category(
                slug=slug, name=name, parent_id=parent.id if parent else None
            )
            session.add(categories[slug])
            session.flush()
        return categories[slug]

    return category


def _suppliers(session: Session, names: dict[str, str]) -> dict[str, Supplier]:
    """Suppliers start disabled: none is connected until a real call succeeds."""

    suppliers = {s.code: s for s in session.scalars(select(Supplier))}
    for code, name in names.items():
        if code not in suppliers:
            suppliers[code] = Supplier(name=name, code=code, adapter_key=code, is_active=False)
            session.add(suppliers[code])
    session.flush()
    return suppliers


def _profiles(
    session: Session,
    suppliers: dict[str, Supplier],
    facts: Mapping[str, Mapping[str, object]],
    read_on: date | None = None,
) -> None:
    """Fills only what is still empty: what the team typed is never replaced."""

    known = {p.supplier_id: p for p in session.scalars(select(SupplierProfile))}
    for code, values in facts.items():
        profile = known.get(suppliers[code].id)
        if profile is None:
            session.add(SupplierProfile(supplier_id=suppliers[code].id, read_on=read_on, **values))
            continue
        for field, value in values.items():
            if not getattr(profile, field):
                setattr(profile, field, value)
        profile.read_on = profile.read_on or read_on


def seed_makeup(session: Session) -> None:
    """Idempotent. No return policy is seeded: none of these suppliers publishes one."""

    category = _categories(session)
    root = category("maquillage", "Maquillage", None)
    for slug, (name, children) in MAKEUP_CATEGORIES.items():
        family = category(slug, name, root)
        for child, label in children.items():
            category(f"{slug}-{child}", label, family)
    suppliers = _suppliers(session, MAKEUP_SUPPLIERS)
    facts = {
        code: {"product_types": ["MAKEUP"]}
        | ({"website": WEBSITES[code]} if code in WEBSITES else {})
        for code in MAKEUP_SUPPLIERS
    }
    _profiles(session, suppliers, facts)


# What each supplier's own site says, unless noted: see docs/suppliers/PARFUMS.md.
FRAGRANCE_READ_ON = date(2026, 12, 18)
FRAGRANCE_SUPPLIERS: dict[str, tuple[str, dict[str, object]]] = {
    "dropfragrance": (
        "DropFragrance",
        {
            "website": "https://www.dropfragrance.com/",
            "product_types": ["FRAGRANCE"],
            "dropshipping_policy": "Dropshipping annoncé, livraison directe chez le client.",
            "access_fees": "Deux formules affichées : 49 € et 499 € + 19 €.",
            "api_docs_url": "https://www.dropfragrance.com/fr/docs",
            "api_authentication": "En-tête X-API-Key, formule PRO ou BOUTIQUE",
            "api_limits": "PRO : 1 000 requêtes par heure. BOUTIQUE : illimité.",
            "notes": "Annonce une API REST, des webhooks et un export CSV ou Excel quotidien. "
            "Livraison au Canada, retours et autorisation de revente des marques : non précisés.",
        },
    ),
    "fragrancex": (
        "FragranceX",
        {
            "website": "https://www.fragrancex.com/",
            "product_types": ["FRAGRANCE"],
            "api_authentication": "API Access ID et clé remis par FragranceX (selon Flxpoint).",
            "notes": "Site non lu : il refuse la lecture automatique. API et dropshipping connus "
            "seulement par Flxpoint et Order Desk. Livraison au Canada non confirmée.",
        },
    ),
    "southbeachperfumes": (
        "South Beach Perfumes",
        {
            "website": "https://www.southbeachperfumes.com/",
            "product_types": ["FRAGRANCE"],
            "warehouses": "Floride, États-Unis",
            "handling_time": "1 à 2 jours ouvrés (annoncé)",
            "notes": "Site de vente au détail. Aucun programme de dropshipping ni API trouvés.",
        },
    ),
    "perfumehaus": (
        "The Perfume Haus",
        {
            "website": "https://www.theperfumehaus.com/",
            "product_types": ["FRAGRANCE"],
            "notes": "Prix en livres sterling. Aucun dropshipping ni API trouvés. Le Canada est "
            "absent de sa liste de régions.",
        },
    ),
    "jubilee": (
        "Jubilee",
        {
            "warehouses": "États-Unis et Canada",
            "access_fees": "À partir de 39,99 $ US par mois, essai gratuit.",
            "notes": "Aucune API publique. Présence de parfums au catalogue à vérifier.",
        },
    ),
    "cjdropshipping": (
        "CJdropshipping",
        {
            "website": "https://cjdropshipping.com/",
            "api_docs_url": "https://developers.cjdropshipping.com/en/api/api2/api/product.html",
            "api_authentication": "En-tête CJ-Access-Token",
            "notes": "Parfums conformes, transport des liquides et livraison au Canada à vérifier.",
        },
    ),
}


def seed_fragrance(session: Session) -> None:
    """Idempotent. No brand or perfume is assumed, and every supplier starts unverified."""

    category = _categories(session)
    root = category("parfums", "Parfums", None)
    for slug, (name, children) in FRAGRANCE_CATEGORIES.items():
        family = category(slug, name, root)
        for child, label in children.items():
            category(f"{slug}-{child}", label, family)

    suppliers = _suppliers(session, {code: name for code, (name, _) in FRAGRANCE_SUPPLIERS.items()})
    facts = {code: values for code, (_, values) in FRAGRANCE_SUPPLIERS.items()}
    _profiles(session, suppliers, facts, FRAGRANCE_READ_ON)


FASHION_CATEGORIES = {
    "mode-femme": (
        "Vêtements femme",
        {
            "robes-courtes": "Robes courtes",
            "robes-longues": "Robes longues",
            "robes-de-soiree": "Robes de soirée",
            "robes-de-ceremonie": "Robes de cérémonie",
            "robes-de-cocktail": "Robes de cocktail",
            "ensembles-deux-pieces": "Ensembles deux pièces",
            "tops-et-chemisiers": "Tops et chemisiers",
            "t-shirts": "T-shirts",
            "bodys": "Bodys",
            "pulls-et-cardigans": "Pulls et cardigans",
            "sweats-et-hoodies": "Sweats et hoodies",
            "jeans": "Jeans",
            "pantalons": "Pantalons",
            "leggings": "Leggings",
            "jupes": "Jupes",
            "shorts": "Shorts",
            "combinaisons": "Combinaisons",
            "vestes": "Vestes",
            "blazers": "Blazers",
            "manteaux": "Manteaux",
            "trench-coats": "Trench-coats",
            "vetements-de-sport": "Vêtements de sport",
            "vetements-de-plage": "Vêtements de plage",
            "lingerie-et-vetements-de-nuit": "Lingerie et vêtements de nuit",
        },
    ),
    "mode-homme": (
        "Vêtements homme",
        {
            "t-shirts": "T-shirts",
            "chemises": "Chemises",
            "polos": "Polos",
            "sweats": "Sweats",
            "hoodies": "Hoodies",
            "pulls": "Pulls",
            "jeans": "Jeans",
            "pantalons": "Pantalons",
            "shorts": "Shorts",
            "costumes": "Costumes",
            "blazers": "Blazers",
            "vestes": "Vestes",
            "manteaux": "Manteaux",
            "survetements": "Survêtements",
            "vetements-de-sport": "Vêtements de sport",
            "vetements-de-plage": "Vêtements de plage",
            "sous-vetements": "Sous-vêtements",
            "vetements-de-nuit": "Vêtements de nuit",
        },
    ),
    "mode-unisexe": (
        "Mode unisexe",
        {
            "t-shirts": "T-shirts",
            "hoodies": "Hoodies",
            "sweats": "Sweats",
            "joggers": "Joggers",
            "jeans": "Jeans",
            "vestes": "Vestes",
            "survetements": "Survêtements",
            "collections-streetwear": "Collections streetwear",
            "collections-minimalistes": "Collections minimalistes",
        },
    ),
    "mode-enfant": (
        "Mode enfant",
        {
            "bebe": "Bébé",
            "fille": "Fille",
            "garcon": "Garçon",
            "vetements-scolaires": "Vêtements scolaires",
            "vetements-de-ceremonie": "Vêtements de cérémonie",
            "chaussures-enfant": "Chaussures enfant",
            "accessoires-enfant": "Accessoires enfant",
        },
    ),
    "chaussures-femme": (
        "Chaussures femme",
        {
            "escarpins": "Escarpins",
            "talons-hauts": "Talons hauts",
            "talons-moyens": "Talons moyens",
            "ballerines": "Ballerines",
            "mocassins": "Mocassins",
            "sneakers": "Sneakers",
            "baskets": "Baskets",
            "bottines": "Bottines",
            "bottes": "Bottes",
            "sandales": "Sandales",
            "claquettes": "Claquettes",
            "mules": "Mules",
            "chaussures-de-soiree": "Chaussures de soirée",
            "chaussures-de-ceremonie": "Chaussures de cérémonie",
            "chaussures-de-sport": "Chaussures de sport",
        },
    ),
    "chaussures-homme": (
        "Chaussures homme",
        {
            "sneakers": "Sneakers",
            "baskets": "Baskets",
            "chaussures-habillees": "Chaussures habillées",
            "mocassins": "Mocassins",
            "derbies": "Derbies",
            "richelieus": "Richelieus",
            "bottes": "Bottes",
            "bottines": "Bottines",
            "sandales": "Sandales",
            "claquettes": "Claquettes",
            "chaussures-de-sport": "Chaussures de sport",
        },
    ),
    "sacs": (
        "Sacs à main et maroquinerie",
        {
            "sacs-a-main": "Sacs à main",
            "sacs-bandouliere": "Sacs bandoulière",
            "sacs-portes-epaule": "Sacs portés épaule",
            "sacs-cabas": "Sacs cabas",
            "tote-bags": "Tote bags",
            "mini-sacs": "Mini-sacs",
            "sacs-de-soiree": "Sacs de soirée",
            "pochettes": "Pochettes",
            "sacs-a-dos": "Sacs à dos",
            "sacs-de-voyage": "Sacs de voyage",
            "sacs-de-travail": "Sacs de travail",
            "portefeuilles": "Portefeuilles",
            "porte-cartes": "Porte-cartes",
            "porte-monnaie": "Porte-monnaie",
            "sacs-de-plage": "Sacs de plage",
        },
    ),
    "accessoires-mode": (
        "Accessoires de mode",
        {
            "ceintures": "Ceintures",
            "lunettes-de-soleil": "Lunettes de soleil",
            "echarpes": "Écharpes",
            "foulards": "Foulards",
            "bonnets": "Bonnets",
            "casquettes": "Casquettes",
            "chapeaux": "Chapeaux",
            "gants": "Gants",
            "cravates": "Cravates",
            "noeuds-papillon": "Nœuds papillon",
            "chaussettes": "Chaussettes",
            "accessoires-de-cheveux": "Accessoires de cheveux",
            "accessoires-de-maroquinerie": "Accessoires de maroquinerie",
        },
    ),
}


FASHION_TYPES = ["APPAREL", "FOOTWEAR", "BAG", "FASHION_ACCESSORY"]
# What each supplier's own pages say: see docs/suppliers/MODE.md.
FASHION_READ_ON = date(2026, 12, 19)
FASHION_SUPPLIERS: dict[str, tuple[str, dict[str, object]]] = {
    "syncee": (
        "Syncee",
        {
            "website": "https://syncee.com/",
            "product_types": FASHION_TYPES,
            "api_docs_url": "https://connect.syncee.com/v1/docs",
            "api_authentication": "En-tête Authorization: Bearer sk_…, jeton d'une boutique "
            "« Custom store (API) » (Settings > Developer).",
            "api_limits": "Requêtes par minute selon la formule (rate_limit_per_minute).",
            "access_fees": "Abonnement Syncee qui inclut la Custom store (API) ; prix non lu.",
            "notes": "Place de marché de fournisseurs. Connecteur : catalogue, commandes "
            "(clé d'idempotence), suivi. Les commandes se paient sur syncee.com. Livraison au "
            "Canada et aux États-Unis à vérifier fournisseur par fournisseur. Que le prix de "
            "variante soit le prix facturé n'est pas écrit : à confirmer à la première commande.",
        },
    ),
    "brandsgateway": (
        "BrandsGateway",
        {
            "website": "https://brandsgateway.com/",
            "product_types": FASHION_TYPES,
            "api_docs_url": "https://nova.shopwoo.com/api/v1/docs",
            "api_authentication": "En-tête Authorization: Bearer, jeton du compte (Basic en "
            "cours de retrait).",
            "access_fees": "Formule « REST API/CSV » requise, 395 € par mois affichés, plus "
            "l'abonnement dropshipping de la boutique.",
            "notes": "API documentée : catalogue, commandes, paiement par portefeuille protégé "
            "par request_key, suivi, mode test. Non connecté : la devise des prix du catalogue, "
            "le sens de regular_price (prix d'achat ou prix conseillé) et les pays livrés ne "
            "sont pas documentés. À demander au support avant de brancher.",
        },
    ),
    "bigbuy": (
        "BigBuy",
        {
            "website": "https://www.bigbuy.eu/",
            "product_types": FASHION_TYPES,
            "api_docs_url": "https://api.bigbuy.eu/rest/doc",
            "api_authentication": "En-tête Authorization: Bearer (JWT).",
            "api_limits": "Limite par route, par exemple 10 lectures de prix par heure.",
            "warehouses": "Europe",
            "notes": "API documentée : catalogue, prix de gros, stock, commandes, frais de port "
            "par pays, suivi. Non connecté : livraison au Canada et aux États-Unis et offre mode "
            "à vérifier. Le site public refuse la lecture automatique.",
        },
    ),
    "trendsi": (
        "Trendsi",
        {
            "website": "https://www.trendsi.com/",
            "product_types": FASHION_TYPES,
            "warehouses": "États-Unis et entrepôts à l'étranger",
            "delivery_countries": ["CA", "US"],
            "dropshipping_policy": "Dropshipping gratuit jusqu'à 500 produits listés (annoncé).",
            "notes": "Aucune API publique : intégrations Shopify et TikTok Shop seulement.",
        },
    ),
    "fashiongo": (
        "FashionGo",
        {
            "website": "https://www.fashiongo.net/",
            "product_types": FASHION_TYPES,
            "notes": "Place de marché de gros : inscription avec permis de revendeur, validée "
            "en 1 à 2 jours ouvrés. Aucun dropshipping ni API pour les détaillants trouvés.",
        },
    ),
    "spocket": (
        "Spocket",
        {
            "website": "https://www.spocket.co/",
            "product_types": FASHION_TYPES,
            "notes": "Aucune documentation d'API officielle trouvée (developers.spocket.co "
            "n'existe pas). Ne pas brancher sans documentation officielle.",
        },
    ),
    "avasam": (
        "Avasam",
        {
            "website": "https://www.avasam.com/",
            "product_types": FASHION_TYPES,
            "api_docs_url": "https://help.avasam.com/api",
            "api_authentication": "Jeton demandé avec la consumer key et la secret key du "
            "compte vendeur.",
            "notes": "API vendeur documentée : catalogue, stock, création de commande. Exemples "
            "au Royaume-Uni en livres ; livraison au Canada et aux États-Unis non indiquée.",
        },
    ),
}


FASHION_COLLECTIONS = {
    "casual": "Casual",
    "chic": "Chic",
    "elegant": "Élégant",
    "business": "Business",
    "streetwear": "Streetwear",
    "sport": "Sport",
    "luxe": "Luxe",
    "minimaliste": "Minimaliste",
    "soiree": "Soirée",
    "vacances": "Vacances",
    "mariage": "Mariage",
    "ete": "Été",
    "hiver": "Hiver",
    "printemps": "Printemps",
    "automne": "Automne",
}


def seed_fashion(session: Session) -> None:
    """Idempotent. No brand or garment is assumed, and every supplier starts unverified."""

    category = _categories(session)
    root = category("mode", "Mode", None)
    for slug, (name, children) in FASHION_CATEGORIES.items():
        family = category(slug, name, root)
        for child, label in children.items():
            category(f"{slug}-{child}", label, family)

    suppliers = _suppliers(session, {code: name for code, (name, _) in FASHION_SUPPLIERS.items()})
    facts = {code: values for code, (_, values) in FASHION_SUPPLIERS.items()}
    _profiles(session, suppliers, facts, FASHION_READ_ON)

    # Empty drafts: invisible in the shop until a published product is added and they are published.
    slugs = set(session.scalars(select(Collection.slug)))
    for slug, title in FASHION_COLLECTIONS.items():
        if slug not in slugs:
            session.add(Collection(kind=CollectionKind.COLLECTION, slug=slug, title=title))


# Wigs, lace and bundles. What each supplier's own site says, read on HAIR_READ_ON: see
# docs/suppliers/CHEVEUX.md. None has a public API: orders are placed by hand.
HAIR_READ_ON = date(2026, 12, 21)
HAIR_TYPES = ["HUMAN_HAIR"]
HAIR_SUPPLIERS: dict[str, tuple[str, dict[str, object]]] = {
    "dropshipbeauty": (
        "Dropship Beauty",
        {
            "website": "https://www.dropshipbeauty.com/",
            "product_types": HAIR_TYPES,
            "warehouses": "Atlanta, Géorgie, États-Unis",
            "delivery_countries": ["US"],
            "handling_time": "Expédié le jour même pour une commande passée avant midi, du lundi "
            "au vendredi (annoncé)",
            "shipping_fees": "6,95 $ US en standard, 24 $ US en FedEx Express, par commande",
            "dropshipping_policy": "Sans stock ni minimum ; le prix de gros et le port sont payés "
            "après le paiement du client. Ni nom ni bordereau du fournisseur dans le colis.",
            "access_fees": "Application Shopify : 19,99 $ US par mois ou 199,99 $ US par an, 30 "
            "jours gratuits. Boutique toute faite : 499 $ US ou 899 $ US.",
            "notes": "Société sœur de Private Label Extensions (même entrepôt d'Atlanta) : mèches, "
            "perruques, closures et frontals en lace, extensions à clips, cheveux à tresser. Le "
            "site dit livrer « aux États-Unis seulement » : pas de Canada. Aucune API publique, "
            "seulement son application Shopify. Impressions à votre marque non remboursées.",
        },
    ),
    "privatelabelextensions": (
        "Private Label Extensions",
        {
            "website": "https://www.privatelabelextensions.com/",
            "product_types": HAIR_TYPES,
            "warehouses": "Atlanta, Géorgie, États-Unis",
            "delivery_countries": ["US"],
            "handling_time": "Commande avant 12 h (heure de l'Est) : expédiée le jour même en "
            "général (annoncé)",
            "shipping_fees": "Port offert aux États-Unis au-delà de 99 $ US",
            "dropshipping_policy": "Sans stock ni minimum. Le colis porte votre marque : ni nom ni "
            "coordonnées du fournisseur. Commandes par l'application Dropship Beauty.",
            "notes": "Perruques lace 13x4 transparente (108 à 190 $ US), mèches à partir de 44 $ "
            "US, closures 2x6 à 7x7, frontals 13x4 et 13x6 HD, perruques sans colle, U part, V "
            "part. Retours sous 30 jours annoncés. Aucune livraison hors des États-Unis citée.",
        },
    ),
    "jazzwigs": (
        "JAZZWIGS",
        {
            "website": "https://jazzwigs.com/",
            "product_types": HAIR_TYPES,
            "warehouses": "Usine, lieu non précisé",
            "delivery_countries": ["CA", "US"],
            "handling_time": "En stock : sous 24 h, 48 h au plus ; hors stock : 2 à 3 jours ouvrés",
            "shipping_time": "3 à 5 jours ouvrés vers le Canada et les États-Unis (annoncé)",
            "shipping_fees": "Selon le poids. Droits, TVA et douane à la charge du destinataire.",
            "dropshipping_policy": "Dropshipping pour les articles et acheteurs admissibles, "
            "emballage neutre par défaut, adresse de l'usine masquable sur l'étiquette.",
            "notes": "Mèches vietnamiennes brutes et cambodgiennes vierges, blond #613, closures "
            "HD 2x6 à 7x7, frontals 13x4 et 13x6, perruques HD lace et sur mesure, extensions. "
            "Dès un article. Aucune API. Droits de douane payés par le client : à vérifier.",
        },
    ),
    "helenehair": (
        "Helene Hair",
        {
            "website": "https://helenehair.com/",
            "product_types": ["HUMAN_HAIR", "SYNTHETIC_HAIR"],
            "dropshipping_policy": "Expédie les commandes admissibles à vos clients, selon le "
            "modèle et la destination : confirmer avant de mettre en vente. Payé à la commande.",
            "notes": "Perruques lace 13x6, 13x4x1 et 13x4, toppers, compléments pour hommes, "
            "closures HD, extensions, perruques synthétiques. Gros : 30 perruques minimum. Pays "
            "livrés, entrepôt, délais et retours non publiés. Aucune API.",
        },
    ),
    "newtimeshair": (
        "Newtimes Hair",
        {
            "website": "https://www.newtimeshair.com/",
            "product_types": HAIR_TYPES,
            "warehouses": "Bureaux à Fort Lauderdale (Floride) et Walnut (Californie)",
            "notes": "Fabricant de compléments capillaires, toppers et perruques. Programme de "
            "dropshipping annoncé ; 299 $ US d'acompte pour qui veut surtout des photos. Site "
            "refusé à la lecture automatique : faits relevés par une recherche, à confirmer.",
        },
    ),
}


def seed_hair(session: Session) -> None:
    """Idempotent. Suppliers only: they start disabled and unverified."""

    names = {code: name for code, (name, _) in HAIR_SUPPLIERS.items()}
    suppliers = _suppliers(session, names)
    facts = {code: values for code, (_, values) in HAIR_SUPPLIERS.items()}
    _profiles(session, suppliers, facts, HAIR_READ_ON)
    seed_packaging(session)


def seed_jewelry(session: Session) -> None:
    """Idempotent. Suppliers start disabled: none is connected until tested."""

    category = _categories(session)
    root = category("bijoux", "Bijoux", None)
    for slug, (name, pieces) in JEWELRY_CATEGORIES.items():
        family = category(slug, name, root)
        for piece in pieces.split():
            category(f"{slug}-{piece}", _PIECES[piece], family)

    names = {code: code.capitalize() for code in JEWELRY_SUPPLIERS} | {"mynsu": "MYNSU"}
    suppliers = _suppliers(session, names)
    facts = {code: {"product_types": ["JEWELRY"], "website": WEBSITES[code]} for code in names}
    _profiles(session, suppliers, facts)

    mynsu = suppliers["mynsu"].id
    if not session.scalar(
        select(SupplierReturnPolicy.id).where(SupplierReturnPolicy.supplier_id == mynsu)
    ):
        # Partner terms as published on 2026-12-11; check them before relying on them.
        session.add(
            SupplierReturnPolicy(
                supplier_id=mynsu,
                defect_claim_days=3,
                wrong_item_claim_days=3,
                lost_parcel_claim_days=30,
                change_of_mind_days=0,
                refund_conditions="Les commandes au prix partenaire sont des ventes fermes.",
                replacement_conditions="Défaut, erreur ou dommage au transport : remplacement "
                "ou avoir. Échange de taille : écrire dans les 15 jours suivant la livraison.",
                source_url="https://mynsujewelry.com/pages/partner-program-facts",
            )
        )


_BRANVAS = "https://branvas.com/"
_MYNSU = "https://mynsujewelry.com/pages/custom-packaging"
_MYNSU_FACTS = "https://mynsujewelry.com/pages/partner-program-facts"
_CJ = "https://cjdropshipping.com/customPackaging"
_DSB = "https://www.dropshipbeauty.com/"
_PLE = "https://www.privatelabelextensions.com/pages/dropshipping-hair-extensions"
_JAZZ = "https://jazzwigs.com/pages/wholesale-hair-program"
_HELENE = "https://helenehair.com/private-label/"
PACKAGING_READ_ON = date(2026, 12, 18)


def _same(capabilities: tuple[str, ...], **facts: object) -> dict[str, dict[str, object]]:
    """Several capabilities a supplier announces in one sentence."""

    return {capability: dict(facts) for capability in capabilities}


# What each supplier's own site says, and nothing more: see docs/suppliers/PACKAGING.md.
# No supplier mentions assembling several products, so no row says so.
ADVERTISED_PACKAGING: dict[str, dict[str, dict[str, object]]] = {
    "branvas": {
        "CUSTOM_LOGO_PACKAGING": {"source_url": _BRANVAS, "production_days": 5},
        "BRANDED_GIFT_BOX": {
            "source_url": _BRANVAS,
            "production_days": 5,
            "evidence": "Boîte tiroir au logo, comprise dans l'abonnement.",
        },
        "CUSTOM_OUTER_PACKAGING": {"source_url": _BRANVAS, "production_days": 5},
        "THANK_YOU_CARDS": {"source_url": _BRANVAS},
        "CUSTOM_INSERTS": {
            "source_url": "https://branvas.com/pricing",
            "evidence": "Abonnement VIP seulement (149 $ US par mois).",
        },
        "BLIND_DROPSHIPPING": {"source_url": _BRANVAS},
    },
    "mynsu": {
        capability: {
            "source_url": _MYNSU,
            "minimum_quantity": 10,
            "unit_price": Decimal("6.99"),
            "setup_fee": Decimal("49.99"),
            "production_days": 15,
            "materials": "Cuir synthétique, coque en plastique",
            "colors": "Bordeaux, champagne, marine, vert foncé, brun",
            "api_supported": True,
            "evidence": "4,99 à 6,99 $ US la boîte selon le modèle (prix maximum retenu). "
            "Minimum 10 par couleur, frais de 49,99 $ US par modèle et par série.",
        }
        for capability in ("CUSTOM_LOGO_PACKAGING", "BRANDED_GIFT_BOX")
    }
    | {
        "CUSTOM_INSERTS": {
            "source_url": _MYNSU_FACTS,
            "evidence": "Nos propres cartes glissées dans le colis. Montant des frais non publié.",
        },
        "BLIND_DROPSHIPPING": {"source_url": _MYNSU_FACTS},
    },
    "cjdropshipping": {
        capability: {
            "source_url": _CJ,
            "minimum_quantity": 1,
            "evidence": "Emballage relié au produit dans le portail CJ. Prix non publiés.",
        }
        for capability in ("CUSTOM_LOGO_PACKAGING", "CUSTOM_OUTER_PACKAGING")
    },
    "dropshipbeauty": {
        "BLIND_DROPSHIPPING": {
            "source_url": _DSB,
            "evidence": "Ni nom ni bordereau du fournisseur ; retours à une adresse neutre.",
        },
        "CUSTOM_LABEL": {
            "source_url": _DSB,
            "evidence": "Étiquettes et bandes de mèches à votre logo, 175 $ US, maquette validée.",
        },
        "CUSTOM_POUCHES": {
            "source_url": _DSB,
            "evidence": "Sacs à partir de 175 $ US, bonnets en satin à partir de 195 $ US.",
        },
    },
    "privatelabelextensions": {
        "BLIND_DROPSHIPPING": {
            "source_url": _PLE,
            "evidence": "Ni nom ni coordonnées du fournisseur dans le colis.",
        },
        "CUSTOM_OUTER_PACKAGING": {
            "source_url": _PLE,
            "evidence": "Vous envoyez votre logo et votre emballage. Conditions non publiées.",
        },
    },
    "jazzwigs": {
        "BLIND_DROPSHIPPING": {
            "source_url": _JAZZ,
            "evidence": "Emballage neutre ; adresse de l'usine masquable sur l'étiquette.",
        },
        **_same(
            ("CUSTOM_LOGO_PACKAGING", "CUSTOM_POUCHES", "CUSTOM_LABEL", "THANK_YOU_CARDS"),
            source_url=_JAZZ,
            evidence="Acheteurs de gros réguliers seulement ; minimum et prix sur devis.",
        ),
    },
    "helenehair": {
        "BLIND_DROPSHIPPING": {"source_url": _HELENE, "evidence": "Annoncé pour les dropshippers."},
        **_same(
            ("BRANDED_GIFT_BOX", "CUSTOM_POUCHES", "CUSTOM_LABEL", "THANK_YOU_CARDS"),
            source_url=_HELENE,
            production_days=15,
            evidence="Boîtes en soie ou magnétiques, sacs, étiquettes, cartes ; 10 à 15 jours "
            "ouvrés après accord ; minimum sur devis ; logo simple offert à la 1re commande.",
        ),
    },
}


def seed_packaging(session: Session) -> None:
    """Idempotent. Never touches an existing row: the team may have confirmed or refused it."""

    names = {"branvas": "Branvas", "mynsu": "MYNSU", "cjdropshipping": "CJdropshipping"}
    names |= {code: name for code, (name, _) in HAIR_SUPPLIERS.items()}
    suppliers = _suppliers(session, {code: names[code] for code in ADVERTISED_PACKAGING})
    known = {
        (o.supplier_id, o.capability.value)
        for o in session.scalars(select(SupplierPackagingOption))
    }
    for code, options in ADVERTISED_PACKAGING.items():
        supplier_id = suppliers[code].id
        for capability, facts in options.items():
            if (supplier_id, capability) not in known:
                session.add(
                    SupplierPackagingOption(
                        supplier_id=supplier_id,
                        capability=PackagingCapability(capability),
                        status=PackagingStatus.ADVERTISED,
                        verified_on=HAIR_READ_ON if code in HAIR_SUPPLIERS else PACKAGING_READ_ON,
                        **facts,
                    )
                )


def rotate_credentials(session: Session, cipher: CredentialCipher) -> int:
    """Encrypts every stored secret again with the current key. Then the old keys can go."""

    count = 0
    for credential in session.scalars(select(SupplierCredential)):
        credential.ciphertext = cipher.rotate(credential.ciphertext)
        count += 1
    for user in session.scalars(select(User).where(User.totp_secret.is_not(None))):
        assert user.totp_secret is not None
        user.totp_secret = cipher.rotate(user.totp_secret)
        count += 1
    return count


def reset_mfa(session: Session, email: str) -> None:
    """Lost phone: removes the authenticator and ends every session."""

    user = session.scalar(select(User).where(User.email == email.lower()))
    if user is None:
        raise click.ClickException("No user with this email.")
    user.totp_secret = user.totp_enabled_at = user.totp_last_step = None
    user.auth_version += 1
    session.add(AuditLog(action="auth.mfa_reset", entity_type="user", entity_id=user.id))


def register_commands(app: Flask) -> None:
    @app.cli.command("index-photos")
    def index_photos_command() -> None:
        count = app.extensions["container"].photo_search_service.index_missing()
        click.echo(f"{count} photos prepared for the search by photo. Run again until 0.")

    @app.cli.command("seed-packaging")
    def seed_packaging_command() -> None:
        with app.extensions["container"].database.session() as session:
            seed_packaging(session)
        click.echo("Supplier packaging profiles are up to date.")

    @app.cli.command("seed-jewelry")
    def seed_jewelry_command() -> None:
        with app.extensions["container"].database.session() as session:
            seed_jewelry(session)
        click.echo("Jewelry categories and suppliers are up to date.")

    @app.cli.command("seed-makeup")
    def seed_makeup_command() -> None:
        with app.extensions["container"].database.session() as session:
            seed_makeup(session)
        click.echo("Makeup categories and suppliers are up to date.")

    @app.cli.command("seed-fragrance")
    def seed_fragrance_command() -> None:
        with app.extensions["container"].database.session() as session:
            seed_fragrance(session)
        click.echo("Perfume categories and suppliers are up to date.")

    @app.cli.command("seed-hair")
    def seed_hair_command() -> None:
        with app.extensions["container"].database.session() as session:
            seed_hair(session)
        click.echo("Hair suppliers are up to date: disabled and unverified.")

    @app.cli.command("seed-fashion")
    def seed_fashion_command() -> None:
        with app.extensions["container"].database.session() as session:
            seed_fashion(session)
        click.echo("Fashion categories, suppliers and collections are up to date.")

    @app.cli.command("seed-rbac")
    def seed_command() -> None:
        with app.extensions["container"].database.session() as session:
            seed_rbac(session)
        click.echo("Roles and permissions are up to date.")

    @app.cli.command("create-admin")
    @click.option("--email", prompt=True)
    @click.password_option()
    def create_admin_command(email: str, password: str) -> None:
        with app.extensions["container"].database.session() as session:
            create_admin_user(session, email, password)
        click.echo("Administrator created.")

    @app.cli.command("reset-mfa")
    @click.option("--email", prompt=True)
    def reset_mfa_command(email: str) -> None:
        with app.extensions["container"].database.session() as session:
            reset_mfa(session, email)
        click.echo("Two-step sign-in removed. Staff must turn it on again at the next sign-in.")

    @app.cli.command("rotate-credentials")
    def rotate_credentials_command() -> None:
        """After putting the new key in CREDENTIAL_ENCRYPTION_KEY and the previous one in
        CREDENTIAL_ENCRYPTION_KEYS_OLD."""

        cipher = CredentialCipher(app.extensions["settings"])
        with app.extensions["container"].database.session() as session:
            count = rotate_credentials(session, cipher)
        click.echo(f"{count} secrets encrypted with the current key. The old key can be removed.")

    @app.cli.command("purge-tokens")
    def purge_tokens_command() -> None:
        count = app.extensions["container"].auth_service.purge_expired()
        click.echo(f"{count} expired tokens and links deleted.")

    @app.cli.command("backup")
    @click.argument("path", type=click.Path(dir_okay=False, path_type=Path))
    def backup_command(path: Path) -> None:
        """Writes an encrypted copy of the database to PATH."""

        services = app.extensions["container"]
        path.write_bytes(dump(services.database.engine, services.cipher))
        click.echo(f"Copy written to {path}. It opens only with CREDENTIAL_ENCRYPTION_KEY.")

    @app.cli.command("restore")
    @click.argument("path", type=click.Path(exists=True, dir_okay=False, path_type=Path))
    def restore_command(path: Path) -> None:
        """Puts a copy back into an empty database where the migrations were applied."""

        services = app.extensions["container"]
        try:
            count = restore(services.database.engine, services.cipher, path.read_bytes())
        except ValueError as exc:
            raise click.ClickException(f"Nothing was restored: {exc}.") from exc
        click.echo(f"{count} rows restored.")
