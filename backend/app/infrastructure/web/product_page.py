"""Reads what a shop's product page publishes about the product, for a draft to check."""

import html
import json
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.error import HTTPError
from urllib.parse import urljoin
from urllib.request import Request, build_opener

from app.infrastructure.vision.remote_image import _NoRedirect, is_public_https

PAGE_LIMIT = 3_000_000
MAX_IMAGES = 10


class PageError(Exception):
    """The page could not be read: blocked, missing, too large or not a public address."""


@dataclass
class ProductPage:
    source_url: str
    title: str = ""
    description: str = ""
    images: list[str] = field(default_factory=list)
    price: str = ""
    currency: str = ""
    brand: str = ""
    sku: str = ""


def read_product_page(url: str) -> ProductPage:
    final_url, page = fetch_page(url)
    return parse_product(page, final_url)


def fetch_page(url: str) -> tuple[str, str]:
    """Follows up to three redirects, checking every address before connecting to it."""

    for _ in range(4):
        try:
            if not is_public_https(url):
                raise PageError("Only public https addresses can be read.")
            request = Request(  # noqa: S310 - the scheme and host are checked just above
                url,
                headers={
                    "User-Agent": "Mozilla/5.0 (compatible; catalog-import)",
                    "Accept": "text/html,application/xhtml+xml",
                },
            )
            with build_opener(_NoRedirect).open(request, timeout=10) as response:
                body: bytes = response.read(PAGE_LIMIT + 1)
                charset = response.headers.get_content_charset() or "utf-8"
        except HTTPError as error:
            location = (
                error.headers.get("Location") if error.code in (301, 302, 303, 307, 308) else None
            )
            if location:
                url = urljoin(url, location)
                continue
            raise PageError(f"The site answered {error.code}.") from error
        except OSError as error:
            raise PageError("The site could not be reached.") from error
        if len(body) > PAGE_LIMIT:
            raise PageError("The page is too large.")
        return url, body.decode(charset, errors="replace")
    raise PageError("Too many redirects.")


class _Collector(HTMLParser):
    """Keeps the JSON-LD blocks and the meta tags: the data shops publish for search engines."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: list[str] = []
        self.meta: dict[str, list[str]] = {}
        self.title = ""
        self._in_json = self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {k: v or "" for k, v in attrs}
        if tag == "script" and "ld+json" in values.get("type", ""):
            self._in_json = True
            self.blocks.append("")
        elif tag == "meta":
            key = (values.get("property") or values.get("name") or "").lower()
            if key and values.get("content"):
                self.meta.setdefault(key, []).append(values["content"])
        elif tag == "title":
            self._in_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self._in_json = False
        elif tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_json:
            self.blocks[-1] += data
        elif self._in_title:
            self.title += data


def parse_product(page: str, url: str) -> ProductPage:
    collector = _Collector()
    collector.feed(page)
    found = ProductPage(source_url=url)
    product = _json_ld_product(collector.blocks)
    if product:
        found.title = _text(product.get("name"))
        found.description = _clean(_text(product.get("description")))
        found.images = _image_urls(product.get("image"))
        found.brand = _text(_named(product.get("brand")))
        found.sku = _text(product.get("sku") or product.get("mpn"))
        found.price, found.currency = _offer(product)

    meta = collector.meta

    def first(*keys: str) -> str:
        return next((meta[k][0].strip() for k in keys if meta.get(k)), "")

    found.title = found.title or first("og:title", "twitter:title") or collector.title.strip()
    found.description = found.description or _clean(
        first("og:description", "description", "twitter:description")
    )
    found.images = found.images or meta.get("og:image", []) + meta.get("og:image:secure_url", [])
    found.price = found.price or first("product:price:amount", "og:price:amount")
    found.currency = found.currency or first("product:price:currency", "og:price:currency")
    found.brand = found.brand or first("product:brand", "og:brand")
    found.images = _absolute(found.images, url)
    found.currency = found.currency.upper()[:3]
    if not found.title:
        raise PageError("The page publishes no product information.")
    return found


def _json_ld_product(blocks: list[str]) -> dict[str, object] | None:
    def walk(node: object) -> dict[str, object] | None:
        if isinstance(node, list):
            return next((p for n in node if (p := walk(n))), None)
        if not isinstance(node, dict):
            return None
        kind = node.get("@type")
        kinds = kind if isinstance(kind, list) else [kind]
        if "Product" in kinds or "ProductGroup" in kinds:
            return node
        return walk(node.get("@graph")) or walk(node.get("mainEntity"))

    for block in blocks:
        try:
            data = json.loads(block)
        except ValueError:
            continue  # broken blocks are common: try the next one
        if product := walk(data):
            return product
    return None


def _offer(product: dict[str, object]) -> tuple[str, str]:
    offers = product.get("offers")
    variants = product.get("hasVariant")
    if not offers and isinstance(variants, list) and variants and isinstance(variants[0], dict):
        offers = variants[0].get("offers")  # a product group: the first model's price
    if isinstance(offers, list):
        offers = offers[0] if offers else None
    if not isinstance(offers, dict):
        return "", ""
    price = offers.get("price") or offers.get("lowPrice")
    specification = offers.get("priceSpecification")
    if price is None and isinstance(specification, dict):
        price = specification.get("price")
    amount = re.sub(r"[^\d.,]", "", str(price or "")).replace(",", ".")
    valid = re.fullmatch(r"\d+(\.\d+)?", amount)
    return (amount if valid else ""), _text(offers.get("priceCurrency"))


def _image_urls(value: object) -> list[str]:
    items = value if isinstance(value, list) else [value]
    return [
        u for item in items if (u := _text(item.get("url") if isinstance(item, dict) else item))
    ]


def _absolute(urls: list[str], base: str) -> list[str]:
    seen: list[str] = []
    for raw in urls:
        url = urljoin(base, raw.strip())
        url = "https:" + url[5:] if url.startswith("http:") else url  # most shops serve both
        if url.startswith("https://") and url not in seen:
            seen.append(url)
    return seen[:MAX_IMAGES]


def _named(value: object) -> object:
    return value.get("name") if isinstance(value, dict) else value


def _text(value: object) -> str:
    return (
        value.strip()
        if isinstance(value, str)
        else str(value)
        if isinstance(value, int | float)
        else ""
    )


def _clean(value: str) -> str:
    """Shops often put HTML in the description: keep the words and the paragraphs."""

    value = re.sub(r"(?i)<br\s*/?>|</(p|li|div|h\d)>", "\n", value)
    value = html.unescape(re.sub(r"<[^>]+>", "", value))
    lines = (re.sub(r"[ \t\u00a0]+", " ", line).strip() for line in value.splitlines())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()[:20000]
