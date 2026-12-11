"""Browser check of every screen: screenshots, horizontal overflow, console errors.

Needs both demo servers running (see scripts/dev_demo.py) and Chromium
(python -m playwright install chromium). It only reads, apart from filling a cart.
Run from backend/:  python -I scripts/ui_check.py [output_folder] [widths]
"""

import re
import sys
from pathlib import Path

from playwright.sync_api import Browser, Page, sync_playwright

BASE = "http://127.0.0.1:3000"
CREDENTIALS = Path(__file__).resolve().parents[1] / "data" / "demo_credentials.txt"
OUTPUT = Path(__file__).resolve().parents[1] / "data" / "ui-screens"
WIDTHS = {375: 812, 430: 932, 768: 1024, 1366: 768, 1440: 900, 1920: 1080}

GUEST = {
    "accueil": "/",
    "conditions": "/conditions",
    "confidentialite": "/confidentialite",
    "retours": "/retours",
    "livraison": "/livraison",
    "contact": "/contact",
    "a-propos": "/a-propos",
    "boutique": "/produits",
    "boutique-vide": "/produits?q=zzz",
    "produit": "/produits/meches-ondulees",
    "marques": "/marques",
    "connexion": "/connexion?m=invalid_credentials",
    "inscription": "/inscription",
    "panier-vide": "/panier",
    "vendeur-invite": "/vendeur",
    "introuvable": "/produits/inexistant",
}
CLIENT = {"compte": "/compte", "panier": "/panier", "commande": "/compte/commandes/DEMO-1"}
ADMIN = {
    "admin-produits": "/admin/produits",
    "admin-produit-nouveau": "/admin/produits/nouveau",
    "admin-produit": "/admin/produits/1",
    "admin-utilisateurs": "/admin/utilisateurs",
    "admin-promos": "/admin/promos",
    "admin-vendeurs": "/admin/vendeurs",
    "admin-fournisseurs": "/admin/fournisseurs",
    "admin-commandes": "/admin/commandes",
    # seed order: branvas=2, merryshine=3, mynsu=4 (1 is the demo haircare supplier)
    "admin-fournisseur-manuel": "/admin/fournisseurs/3",
    "admin-fournisseur-api": "/admin/fournisseurs/4",
}

# Text clipped by a scroll container is fine; the page itself must not scroll sideways.
OVERFLOW = "document.documentElement.scrollWidth - document.documentElement.clientWidth"


def password_for(email: str) -> str:
    text = CREDENTIALS.read_text(encoding="utf-8")
    return re.search(rf"{email}\s+mot de passe : (\S+)", text).group(1)


def new_context(browser: Browser, **options):
    """The looping header video would keep the network busy: serve it empty."""
    context = browser.new_context(base_url=BASE, **options)
    context.route("**/*.webm", lambda route: route.fulfill(body=b"", content_type="video/webm"))
    return context


def sign_in(page: Page, email: str) -> None:
    page.goto(f"{BASE}/connexion")
    page.fill("input[name=email]", email)
    page.fill("input[name=password]", password_for(email))
    page.click("button:has-text('Se connecter')")
    page.wait_for_url("**/compte**")


def visit(browser: Browser, role: str, routes: dict[str, str], output: Path, widths) -> list[str]:
    problems: list[str] = []
    context = new_context(browser)
    page = context.new_page()
    errors: list[str] = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    if role != "invite":
        sign_in(page, f"{'admin' if role == 'admin' else 'client'}@example.com")
    if role == "client":
        page.goto("/produits/meches-ondulees")
        page.click("button:has-text('Ajouter au panier')")
        page.wait_for_url("**/panier**")
    for width in widths:
        page.set_viewport_size({"width": width, "height": WIDTHS.get(width, 900)})
        for name, path in routes.items():
            errors.clear()
            response = page.goto(path, wait_until="networkidle")
            page.wait_for_timeout(1200)  # let entrance animations finish
            page.screenshot(path=output / f"{name}-{width}.png", full_page=True)
            extra = page.evaluate(OVERFLOW)
            if extra > 0:
                problems.append(f"{name} {width}px : défilement horizontal de {extra}px")
            status = response.status if response else 0
            if status >= 400 and name != "introuvable":
                problems.append(f"{name} {width}px : HTTP {status}")
            if name != "introuvable":
                problems += [f"{name} {width}px : console : {e[:200]}" for e in errors]
    context.close()
    return problems


def interactions(browser: Browser, output: Path) -> list[str]:
    """Clicks through what only exists with JavaScript: menus, dialogs, steppers."""
    problems: list[str] = []

    def check(label: str, condition: bool) -> None:
        print(("OK    " if condition else "ECHEC ") + label)
        if not condition:
            problems.append(label)

    mobile = new_context(browser, viewport={"width": 375, "height": 812})
    page = mobile.new_page()
    page.goto("/", wait_until="networkidle")
    page.keyboard.press("Tab")
    check("lien d'evitement au clavier", page.evaluate("document.activeElement.hash") == "#contenu")
    # Text cut off by an overflow-hidden parent does not show up as page overflow.
    right_edge = page.evaluate(
        "Math.max(...[...document.querySelectorAll('main h1, main p, main a')]"
        ".map(e => e.getBoundingClientRect().right))"
    )
    check("accueil mobile : aucun texte coupe", right_edge <= 375)
    menu = page.get_by_role("button", name="Ouvrir le menu")
    menu.click()
    drawer = page.get_by_role("dialog", name="Menu")
    check("menu mobile ouvert", drawer.is_visible())
    page.wait_for_timeout(400)
    page.screenshot(path=output / "menu-mobile.png")
    page.keyboard.press("Escape")
    drawer.wait_for(state="hidden")
    check("menu mobile ferme avec Echap", not drawer.is_visible())
    menu.click()
    drawer.get_by_role("link", name="Marques").click()
    page.wait_for_url("**/marques")
    drawer.wait_for(state="hidden")
    check("menu mobile : navigation et fermeture", not drawer.is_visible())

    page.goto("/produits", wait_until="networkidle")
    texture = page.get_by_label("Texture")
    check("filtres replies sur mobile", not texture.is_visible())
    page.get_by_role("button", name="Filtrer").click()
    texture.select_option("lisse")
    page.get_by_role("button", name="Appliquer les filtres").click()
    page.wait_for_url("**texture=lisse**")
    page.get_by_role("heading", name=re.compile(r"Boutique \(\d+\)")).wait_for()
    check("filtre applique puis panneau referme", not texture.is_visible())
    page.get_by_role("link", name="Lisse Retirer ce filtre").click()
    page.wait_for_url(lambda url: "texture" not in url)
    check("puce de filtre retiree", "texture" not in page.url)

    page.goto("/produits/meches-ondulees", wait_until="networkidle")
    page.get_by_role("button", name="Ajouter au panier").click()
    page.wait_for_url("**/panier")
    quantity = page.get_by_label("Quantit\u00e9", exact=True)
    page.get_by_role("button", name="Augmenter la quantit\u00e9").click()
    check("bouton plus", quantity.input_value() == "2")
    page.get_by_role("button", name="Mettre \u00e0 jour").click()
    page.get_by_text("198,00").first.wait_for()
    check("quantite enregistree", quantity.input_value() == "2")
    page.get_by_role("button", name="Retirer").click()
    page.get_by_role("heading", name="Votre panier est vide").wait_for()
    check("article retire", True)

    page.goto("/connexion", wait_until="networkidle")
    field = page.locator("input[name=password]")
    page.get_by_role("button", name="Afficher").click()
    check("mot de passe affiche", field.get_attribute("type") == "text")
    mobile.close()

    desktop = new_context(browser, viewport={"width": 1440, "height": 900})
    page = desktop.new_page()
    page.goto("/", wait_until="networkidle")
    for _ in range(8):
        page.mouse.wheel(0, 600)
        page.wait_for_timeout(150)
    page.wait_for_timeout(1500)
    hidden = page.evaluate(
        "[...document.querySelectorAll('main section a')]"
        ".filter(e => getComputedStyle(e).visibility === 'hidden').length"
    )
    check("sections revelees au defilement", hidden == 0)
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(500)
    page.screenshot(path=output / "accueil-anime.png", full_page=True)
    page.goto("/connexion", wait_until="networkidle")
    page.wait_for_timeout(2000)
    page.screenshot(path=output / "connexion-anime.png")

    page.goto("http://nadia.localhost:3000/", wait_until="networkidle")
    check("lien vendeur : sous-domaine", page.get_by_text("Chez Nadia").is_visible())
    page.wait_for_timeout(1500)
    page.screenshot(path=output / "boutique-vendeur.png")
    sign_in(page, "vendeur@example.com")
    page.goto("/vendeur", wait_until="networkidle")
    check(
        "espace vendeur : lien affiche", page.get_by_text("nadia.localhost:3000").first.is_visible()
    )
    page.wait_for_timeout(900)
    page.screenshot(path=output / "espace-vendeur.png")
    page.context.clear_cookies()

    sign_in(page, "admin@example.com")
    page.goto("/admin/utilisateurs?q=client", wait_until="networkidle")
    page.get_by_role("button", name="D\u00e9sactiver").click()
    dialog = page.get_by_role("dialog")
    check("confirmation demandee", dialog.is_visible())
    page.wait_for_timeout(300)
    page.screenshot(path=output / "confirmation.png")
    dialog.get_by_role("button", name="Annuler").click()
    check("annulation sans effet", page.get_by_text("Actif", exact=True).is_visible())
    page.get_by_role("button", name="D\u00e9sactiver").click()
    dialog.get_by_role("button", name="D\u00e9sactiver").click()
    page.get_by_text("D\u00e9sactiv\u00e9", exact=True).wait_for()
    check("desactivation confirmee", True)
    page.get_by_role("button", name="R\u00e9activer").click()
    page.get_by_text("D\u00e9sactiv\u00e9", exact=True).wait_for(state="hidden")
    check("reactivation", page.get_by_text("D\u00e9sactiv\u00e9", exact=True).count() == 0)
    desktop.close()

    calm = new_context(browser, reduced_motion="reduce")
    page = calm.new_page()
    page.goto("/", wait_until="networkidle")
    check(
        "mouvement reduit : meches non animees",
        page.evaluate("getComputedStyle(document.querySelector('.meche-dessin')).animationName")
        == "none",
    )
    calm.close()
    return problems


def main() -> int:
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else OUTPUT
    widths = [int(w) for w in sys.argv[2].split(",")] if len(sys.argv) > 2 else list(WIDTHS)
    output.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        for role, routes in (("invite", GUEST), ("client", CLIENT), ("admin", ADMIN)):
            problems += visit(browser, role, routes, output, widths)
        problems += interactions(browser, output)
        browser.close()
    print("\n".join(problems) or "Aucun défaut détecté.")
    print(f"{len(problems)} défaut(s) ; captures dans {output}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
