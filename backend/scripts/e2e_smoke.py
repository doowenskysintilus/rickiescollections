"""End-to-end smoke test of the storefront, submitting its real forms over HTTP.

Needs both demo servers running (see scripts/dev_demo.py). It changes demo data.
Run from backend/:  python -I scripts/e2e_smoke.py
"""

import re
import sys
import uuid
from html import unescape
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.request import HTTPCookieProcessor, Request, build_opener

BASE = "http://127.0.0.1:3000"
CREDENTIALS = Path(__file__).resolve().parents[1] / "data" / "demo_credentials.txt"


class Forms(HTMLParser):
    """Collects each form's fields and visible text."""

    def __init__(self) -> None:
        super().__init__()
        self.forms: list[dict] = []
        self._open: dict | None = None
        self._select: str | None = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "form":
            self._open = {"fields": [], "text": ""}
            self.forms.append(self._open)
        if not self._open:
            return
        if tag == "input" and a.get("name"):
            if a.get("type") in ("checkbox", "radio") and "checked" not in a:
                return
            self._open["fields"].append((a["name"], a.get("value") or ""))
        if tag == "select":
            self._select = a.get("name")
        if tag == "option" and self._select and "selected" in a:
            self._open["fields"].append((self._select, a.get("value") or ""))

    def handle_endtag(self, tag):
        if tag == "form":
            self._open = None
        if tag == "select":
            self._select = None

    def handle_data(self, data):
        if self._open:
            self._open["text"] += data


class Browser:
    def __init__(self) -> None:
        self.cookies = CookieJar()
        self.opener = build_opener(HTTPCookieProcessor(self.cookies))
        self.url = BASE
        self.html = ""

    def open(self, path: str, data: bytes | None = None, headers: dict | None = None) -> str:
        request = Request(urljoin(BASE, path), data=data, headers=headers or {})  # noqa: S310
        try:
            with self.opener.open(request, timeout=90) as response:
                self.url = response.url
                self.html = response.read().decode()
        except HTTPError as error:
            raise AssertionError(f"{path}: HTTP {error.code}") from error
        return self.text()

    def text(self) -> str:
        body = re.sub(r"<script.*?</script>", " ", self.html, flags=re.S)
        plain = re.sub(r"<[^>]+>", " ", body.replace("<!-- -->", ""))
        return re.sub(r"\s+", " ", unescape(plain))

    def submit(self, button: str, values: dict[str, str] | None = None, index: int = 0) -> str:
        parser = Forms()
        parser.feed(self.html)
        matching = [f for f in parser.forms if button in f["text"]]
        assert len(matching) > index, f"no form with '{button}' on {self.url}"
        values = values or {}
        fields = [(n, v) for n, v in matching[index]["fields"] if n not in values]
        fields += list(values.items())
        boundary = uuid.uuid4().hex
        body = "".join(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{n}"\r\n\r\n{v}\r\n'
            for n, v in fields
        )
        return self.open(
            self.url,
            f"{body}--{boundary}--\r\n".encode(),
            {"Content-Type": f"multipart/form-data; boundary={boundary}", "Origin": BASE},
        )


def password_for(email: str) -> str:
    text = CREDENTIALS.read_text(encoding="utf-8")
    return re.search(rf"{email}\s+mot de passe : (\S+)", text).group(1)


failures: list[str] = []


def check(label: str, condition: bool) -> None:
    print(("OK    " if condition else "ECHEC ") + label)
    if not condition:
        failures.append(label)


def main() -> int:
    guest = Browser()
    check("accueil", "La beauté de vos cheveux" in guest.open("/"))
    check("catalogue : 4 produits", "Boutique (4)" in guest.open("/produits"))
    check("filtre texture", "Boutique (1)" in guest.open("/produits?texture=lisse"))
    check("filtre promo", "Promotions (1)" in guest.open("/produits?on_sale=true"))
    check("recherche sans résultat", "Boutique (0)" in guest.open("/produits?q=zzz"))
    check("page marques", "Rickie Collection" in guest.open("/marques"))
    guest.open("/compte")
    check("compte protégé", guest.url.endswith("/connexion"))
    guest.open("/admin/utilisateurs")
    check("admin protégé (anonyme)", guest.url.endswith("/connexion"))

    guest.open("/produits/meches-ondulees")
    page = guest.submit("Ajouter au panier")
    check("invité : ajout au panier en promo", "Sous-total : 99,00 $" in page)
    page = guest.submit("Mettre à jour", {"quantity": "2"})
    check("quantité 2", "Sous-total : 198,00 $" in page and "Panier (2)" in page)
    page = guest.submit("Mettre à jour", {"quantity": "20"})
    check("quantité au-delà du stock refusée", "n'est pas disponible" in page)

    guest.open("/connexion")
    page = guest.submit("Se connecter", {"email": "client@example.com", "password": "faux"})
    check("mauvais mot de passe refusé", "Courriel ou mot de passe incorrect" in page)
    page = guest.submit(
        "Se connecter",
        {"email": "client@example.com", "password": password_for("client@example.com")},
    )
    check("connexion client", "Mon compte" in page and guest.url.endswith("/compte"))
    check("panier invité conservé après connexion", "Panier (2)" in page)
    page = guest.submit("Enregistrer", {"first_name": "Nadia"})
    check("profil modifié", "Enregistré." in page and 'value="Nadia"' in guest.html)
    guest.open("/admin/utilisateurs")
    check("client exclu du tableau de bord", guest.url.endswith("/compte"))
    guest.submit("Se déconnecter")
    check("déconnexion", "Panier (0)" in guest.open("/"))

    admin = Browser()
    admin.open("/connexion")
    admin.submit(
        "Se connecter",
        {"email": "admin@example.com", "password": password_for("admin@example.com")},
    )
    check("connexion admin", "Tableau de bord" in admin.text())
    check("liste des promos", "Articles en promo" in admin.open("/admin/promos"))

    # Articles are sorted by title; the first one is the haircare oil (24.00 CAD).
    page = admin.submit("Appliquer", {"percent": "100"})
    check("rabais de 100 % refusé", "Rabais invalide" in page)
    page = admin.submit("Appliquer", {"percent": "80"})
    check("rabais sous la marge minimale refusé", "Rabais refusé" in page)
    page = admin.submit("Appliquer", {"percent": "18,75"})  # 24.00 - 18.75 % = 19.50
    check("promo appliquée", "Enregistré." in page and "Prix promo 19,50 $" in page)
    check("promo visible en boutique", "19,50 $" in guest.open("/produits?on_sale=true"))
    admin.open("/admin/promos")
    admin.submit("Retirer la promo")
    check("promo retirée", "Promotions (1)" in guest.open("/produits?on_sale=true"))

    page = admin.open("/admin/utilisateurs?q=client")
    check("recherche utilisateur", "client@example.com" in page)
    admin.submit("Désactiver")
    check("compte désactivé", "Désactivé" in admin.text())
    guest.open("/connexion")
    page = guest.submit(
        "Se connecter",
        {"email": "client@example.com", "password": password_for("client@example.com")},
    )
    check("compte désactivé ne peut plus se connecter", "incorrect" in page)
    admin.open("/admin/utilisateurs?q=client")
    admin.submit("Réactiver")
    check("compte réactivé", "Actif" in admin.text())
    admin.open("/admin/utilisateurs?q=admin")
    page = admin.submit("Désactiver")
    check("l'admin ne peut pas se désactiver", "propre accès administrateur" in page)

    newcomer = Browser()
    newcomer.open("/inscription")
    email = f"essai-{uuid.uuid4().hex[:8]}@example.com"
    secret = uuid.uuid4().hex
    identity = {"email": email, "password": secret, "first_name": "Essai", "last_name": "Test"}
    page = newcomer.submit("Créer mon compte", identity)
    check("inscription", email in page)
    slug = f"e2e-{uuid.uuid4().hex[:8]}"
    newcomer.open("/vendeur")
    page = newcomer.submit("Devenir vendeur", {"display_name": "Chez Essai", "slug": slug})
    check("devenir vendeur : lien créé", f"http://{slug}.localhost:3000" in page)
    admin.open("/admin/vendeurs")
    page = admin.submit("Enregistrer le taux", {"percent": "150"})
    check("commission hors limites refusée", "entre 0 et 100" in page)
    page = admin.submit("Enregistrer le taux", {"percent": "12,5"})
    check("commission modifiée par l'admin", "Enregistré." in page)
    check("vendeur voit le taux", "12,5 %" in newcomer.open("/vendeur"))
    visitor = Browser()
    link = {"Host": f"{slug}.localhost:3000"}
    banner = "Boutique recommandée par Chez Essai"
    check("boutique du vendeur", banner in visitor.open("/", headers=link))
    check("visite mémorisée", any(c.name == "hc_ref" for c in visitor.cookies))
    admin.open("/admin/vendeurs")
    admin.submit("Suspendre")
    check("vendeur suspendu", banner not in visitor.open("/", headers=link))

    newcomer.open("/compte")
    page = newcomer.submit(
        "Changer le mot de passe",
        {"current_password": secret, "new_password": secret + "x"},
    )
    check("changement de mot de passe", newcomer.url.split("?")[0].endswith("/connexion"))

    print(f"\n{len(failures)} échec(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
