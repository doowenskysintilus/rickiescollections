"""Fills every category of the local demo shop with fictitious articles and free photos.

Run from backend/, with `python -m scripts.dev_demo --keep` already running:
    python -m scripts.demo_catalogue
It only talks to the local demo API, and skips the articles that already exist.
Photos come from data/catalogue-choix*/found.json (CC0, public domain or CC BY); the credit of
each one is written into the article description and into data/catalogue/CREDITS.txt.
"""

import json
import re
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from playwright.sync_api import sync_playwright

from scripts.demo_english import ENGLISH, english_description

API = "http://127.0.0.1:5077/api/v1"
DATA = Path(__file__).resolve().parents[1] / "data"
PHOTOS = DATA / "catalogue"
SOURCES = ("catalogue-choix", "catalogue-choix2")
LICENCES = {"cc0": "CC0", "pdm": "domaine public", "by": "CC BY"}
NOTICE = "Article fictif de démonstration : il n'est pas en vente et ne sera pas expédié."
UNVERIFIED = (
    "Matière non vérifiée : le classement dans cette catégorie sert seulement à présenter "
    "la boutique et ne constitue aucune garantie sur le métal."
)
CARE = {
    "perruque": "Lavez à l'eau froide avec un shampoing doux, laissez sécher à l'air sur un "
    "support et démêlez des pointes vers la base.",
    "meche": "Démêlez avec un peigne à dents larges, évitez la chaleur forte et rangez à plat.",
    "soin": "Conservez à l'abri de la chaleur. Faites un essai sur une petite zone avant usage.",
    "outil": "Nettoyez à l'eau tiède savonneuse et laissez sécher complètement.",
    "bijou": "Rangez à l'abri de l'humidité, évitez parfums et produits ménagers, essuyez avec "
    "un chiffon doux.",
}
JEWEL_SIZES = {
    "collier": [("45 cm", 0), ("50 cm", 3)],
    "bracelet": [("17 cm", 0), ("19 cm", 2)],
    "bague": [("US 6", 0), ("US 7", 0), ("US 8", 0)],
    "boucles": [("La paire", 0)],
    "pendentif": [("Avec chaîne 45 cm", 0)],
}


def hair(slug, title, category, kind, photos, summary, variants, care="perruque"):
    return {
        "slug": slug, "title": title, "category": category, "type": kind, "photos": photos,
        "summary": summary, "care": care, "variants": variants,
    }  # fmt: skip


def jewel(slug, title, category, shape, price, photos, summary):
    variants = [
        {"name": name, "price": f"{price + extra}.00"} for name, extra in JEWEL_SIZES[shape]
    ]
    return {
        "slug": slug, "title": title, "category": category, "type": "ACCESSORY",
        "photos": photos, "summary": summary, "care": "bijou", "variants": variants,
    }  # fmt: skip


def length(inches, price, texture, color):
    return {
        "name": f"{inches} pouces", "price": price, "length_inches": inches,
        "texture": texture, "color": color,
    }  # fmt: skip


ARTICLES = [
    hair("perruque-longue-flamme", "Perruque longue Flamme", "categorie-1", "SYNTHETIC_HAIR",
         ["perruque2", "perruque3"],
         "Perruque en fibres synthétiques, longue et volumineuse, aux couleurs vives. "
         "Bonnet ajustable.",
         [length(18, "79.00", "ondulée", "roux"), length(22, "95.00", "ondulée", "roux")]),
    hair("meches-bouclees-rive", "Mèches bouclées Rive", "categorie-2", "SYNTHETIC_HAIR",
         ["tresse0", "tresse3", "tresse4"],
         "Paquet de mèches bouclées en fibres synthétiques pour ajouter longueur et volume.",
         [length(18, "69.00", "bouclée", "brun"), length(24, "89.00", "bouclée", "brun")],
         "meche"),
    hair("meches-a-tresser", "Mèches à tresser Atelier", "categorie-2", "SYNTHETIC_HAIR",
         ["meche8", "meche6"],
         "Mèches synthétiques lisses, faciles à séparer, pour les tresses et les nattes collées.",
         [length(20, "18.00", "lisse", "châtain"), length(26, "24.00", "lisse", "châtain")],
         "meche"),
    hair("shampoing-douceur", "Shampoing Douceur", "categorie-3", "HAIRCARE", ["shamp1"],
         "Shampoing de démonstration pour tous types de cheveux et pour les perruques.",
         [{"name": "250 ml", "price": "16.00"}, {"name": "500 ml", "price": "26.00"}], "soin"),
    hair("serum-pointes", "Sérum pour les pointes", "categorie-3", "HAIRCARE", ["shamp4"],
         "Petit flacon de sérum de démonstration, à appliquer sur les longueurs sèches.",
         [{"name": "30 ml", "price": "19.00"}], "soin"),
    hair("brosse-demelante", "Brosse démêlante", "categorie-3", "ACCESSORY", ["brosse1"],
         "Brosse à manche pour démêler les cheveux longs et les mèches sans tirer.",
         [{"name": "Taille unique", "price": "14.00"}], "outil"),
    jewel("collier-guirlande-dore", "Collier Guirlande doré", "acier-inoxydable-colliers",
          "collier", 39, ["collier4"], "Collier de petites fleurs dorées, fermé par un ruban."),
    jewel("collier-medailles", "Collier Médailles", "acier-inoxydable-colliers", "collier", 34,
          ["collier11"], "Collier de perles colorées orné de médailles."),
    jewel("jonc-email", "Jonc fin émaillé", "acier-inoxydable-bracelets", "bracelet", 22,
          ["bracelet8"], "Jonc fin à motifs colorés."),
    jewel("bracelet-maille-doree", "Bracelet Maille dorée", "acier-inoxydable-bracelets",
          "bracelet", 29, ["bracelet4"], "Bracelet large à maille dorée texturée."),
    jewel("bague-rosace", "Bague Rosace perlée", "acier-inoxydable-bagues", "bague", 24,
          ["bague1", "bague4"], "Bague en rosace de perles violettes."),
    jewel("boucles-anneaux-ovales", "Anneaux ovales duo", "acier-inoxydable-boucles", "boucles",
          21, ["argent6"], "Anneaux ovales, une paire dorée et une paire argentée."),
    jewel("pendentif-hirondelle", "Pendentif Hirondelle", "acier-inoxydable-pendentifs",
          "pendentif", 27, ["pendentif5"], "Chaîne fine avec un petit oiseau en vol."),
    jewel("collier-croissant", "Collier Croissant", "argent-925-colliers", "collier", 89,
          ["collier6", "collier8"], "Collier de perles métalliques et pendant en croissant."),
    jewel("collier-torsade", "Collier Torsade et goutte", "argent-925-colliers", "collier", 98,
          ["argent12"], "Collier tressé terminé par une pierre en goutte."),
    jewel("chevaliere-cornaline", "Chevalière Cornaline", "argent-925-bagues", "bague", 74,
          ["argent3", "argent2", "argent5"],
          "Chevalière à pierre rouge orangé gravée, monture ciselée."),
    jewel("bracelets-torsades", "Bracelet torsadé", "argent-925-bracelets", "bracelet", 65,
          ["bracelet11"], "Bracelet torsadé d'inspiration ancienne."),
    jewel("jonc-grave", "Jonc gravé", "argent-925-bracelets", "bracelet", 79,
          ["bracelet10", "bracelet9"], "Jonc massif à décor gravé."),
    jewel("boucles-disques-ciseles", "Boucles Disques ciselés", "argent-925-boucles", "boucles",
          48, ["boucle10"], "Grandes boucles rondes au motif ciselé."),
    jewel("boucles-spirale", "Boucles Spirale", "argent-925-boucles", "boucles", 42,
          ["boucle7"], "Boucles pendantes en volutes ajourées."),
    jewel("pendentif-medaillon", "Pendentif Médaillon", "argent-925-pendentifs", "pendentif", 56,
          ["pendentif8"], "Pendentif ajouré à figure en relief."),
    jewel("pendentif-marteau", "Pendentif Marteau", "argent-925-pendentifs", "pendentif", 59,
          ["pendentif6"], "Pendentif en forme de marteau à décor nordique."),
    hair("coffret-ecrin", "Coffret à bijoux Écrin", "autres-bijoux", "ACCESSORY",
         ["coffret3", "coffret0"],
         "Petit coffret à couvercle pour ranger bagues et boucles d'oreilles.",
         [{"name": "Taille unique", "price": "45.00"}], "outil"),
    hair("bracelet-perles-nacrees", "Bracelet Perles nacrées", "autres-bijoux", "ACCESSORY",
         ["argent9"], "Bracelet de perles nacrées aux tons chauds.",
         [{"name": "Taille ajustable", "price": "18.00"}], "bijou"),
]  # fmt: skip


def call(method, path, token="", body=None, data=None, content_type="application/json"):
    if body is not None:
        data = json.dumps(body).encode()
    headers = {"Content-Type": content_type} if data is not None else {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(API + path, data=data, headers=headers, method=method)  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=60) as response:  # noqa: S310
            content = response.read()
    except urllib.error.HTTPError as error:
        sys.exit(f"{method} {path} -> {error.code} {error.read().decode()[:400]}")
    return json.loads(content) if content else {}


def credits_index():
    index = {}
    for folder in SOURCES:
        found = DATA / folder / "found.json"
        if found.exists():
            for name, item in json.loads(found.read_text("utf-8")).items():
                index[name] = item | {"preview": DATA / folder / f"{name}.jpg"}
    return index


def fetch(page, name, item):
    """The full photo, re-encoded as a JPEG of at most 1400 px. Falls back to the preview."""

    target = PHOTOS / f"{name}.jpg"
    if target.exists():
        return target
    try:
        request = urllib.request.Request(item["url"], headers={"User-Agent": "shop-preview/1.0"})  # noqa: S310
        with urllib.request.urlopen(request, timeout=45) as response:  # noqa: S310
            raw = response.read(30_000_000)
    except OSError:
        raw = item["preview"].read_bytes()
    page.unroute("**/source")
    page.route("**/source", lambda route: route.fulfill(body=raw, content_type="image/jpeg"))
    encoded = page.evaluate(
        """async () => {
            const bitmap = await createImageBitmap(await (await fetch('/source')).blob());
            const scale = Math.min(1, 1400 / Math.max(bitmap.width, bitmap.height));
            const canvas = new OffscreenCanvas(bitmap.width * scale, bitmap.height * scale);
            canvas.getContext('2d').drawImage(bitmap, 0, 0, canvas.width, canvas.height);
            const blob = await canvas.convertToBlob({type: 'image/jpeg', quality: 0.85});
            return Array.from(new Uint8Array(await blob.arrayBuffer()));
        }"""
    )
    target.write_bytes(bytes(encoded))
    return target


def upload(token, product, path, alt):
    boundary = uuid.uuid4().hex
    alt = re.sub(r"[\r\n]", " ", alt)
    data = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="alt_text"\r\n\r\n{alt}\r\n'
        f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{path.name}"\r\n'
        "Content-Type: image/jpeg\r\n\r\n"
    ).encode()
    data += path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    call(
        "POST",
        f"/admin/products/{product}/media",
        token,
        data=data,
        content_type=f"multipart/form-data; boundary={boundary}",
    )


def main():
    password = re.search(
        r"admin@example\.com\s+mot de passe : (\S+)",
        (DATA / "demo_credentials.txt").read_text("utf-8"),
    ).group(1)
    token = call("POST", "/auth/login", body={"email": "admin@example.com", "password": password})[
        "access_token"
    ]
    categories = {c["slug"]: c["id"] for c in call("GET", "/categories")["items"]}
    brand = next(
        b["id"] for b in call("GET", "/brands")["items"] if b["slug"] == "rickie-collection"
    )
    supplier = next(
        s["id"] for s in call("GET", "/admin/suppliers", token)["items"] if s["code"] == "demo"
    )
    existing = {p["title"] for p in call("GET", "/admin/products", token)["items"]}
    index = credits_index()
    PHOTOS.mkdir(exist_ok=True)
    credit_lines = {}
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.route("http://images.invalid/", lambda route: route.fulfill(body="<p></p>"))
        page.goto("http://images.invalid/")
        for article in ARTICLES:
            photos = [(name, fetch(page, name, index[name])) for name in article["photos"]]
            credits = []
            for name, _ in photos:
                item = index[name]
                credit = f"{item['creator'] or 'auteur inconnu'} ({LICENCES[item['licence']]})"
                credits.append(credit)
                credit_lines[name] = f"{article['title']} : {credit}\n  {item['page']}"
            if article["title"] in existing:
                continue
            parts = [article["summary"], f"Entretien : {CARE[article['care']]}"]
            if article["category"].startswith(("acier", "argent")):
                parts.append(UNVERIFIED)
            parts += [NOTICE, "Photos : " + ", ".join(dict.fromkeys(credits)) + "."]
            variants = [
                {"sku": f"DEMO-{article['slug']}-{n}", "currency": "CAD"} | variant
                for n, variant in enumerate(article["variants"], 1)
            ]
            product = call(
                "POST",
                "/admin/products",
                token,
                {
                    "brand_id": brand,
                    "category_id": categories[article["category"]],
                    "title": article["title"],
                    "slug": article["slug"],
                    "product_type": article["type"],
                    "description": (description := "\n\n".join(parts)),
                    "title_en": ENGLISH[article["title"]][0],
                    "description_en": english_description(article["title"], description),
                    "variants": variants,
                },
            )["id"]
            for number, variant in enumerate(
                call("GET", f"/admin/products/{product}", token)["variants"], 1
            ):
                call(
                    "POST",
                    f"/admin/variants/{variant['id']}/offers",
                    token,
                    {
                        "supplier_id": supplier,
                        "supplier_sku": f"{article['slug']}-{number}",
                        "cost": f"{float(article['variants'][0]['price']) * 0.4:.2f}",
                        "currency": "CAD",
                        "stock_quantity": 12,
                        "destination_countries": ["CA", "US"],
                        "delivery_days_min": 5,
                        "delivery_days_max": 10,
                    },
                )
            for number, (_, path) in enumerate(photos, 1):
                upload(token, product, path, f"{article['title']}, photo {number}")
            call("POST", f"/admin/products/{product}/publish", token)
            print("ajouté :", article["title"], flush=True)
        browser.close()
    (PHOTOS / "CREDITS.txt").write_text("\n".join(credit_lines.values()) + "\n", "utf-8")


if __name__ == "__main__":
    main()
