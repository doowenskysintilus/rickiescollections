"""Reads a supplier's price list (CSV or JSON). Nothing is guessed: a doubtful cell is an error.

A wrong cost sells at a loss and a wrong stock sells what does not exist, so a value that can be
read two ways ("1,234") is refused with its line number.
"""

import csv
import io
import json
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any

from app.domain.services.text_search import fold

MAX_ROWS = 20_000
CURRENCIES = ("CAD", "USD", "EUR")
# Column names, as fold() writes them. The first name present in the file wins.
COLUMNS: dict[str, tuple[str, ...]] = {
    "sku": ("sku", "supplier sku", "reference fournisseur", "reference", "ref", "item number"),
    "ean": ("ean", "ean13", "ean 13", "gtin", "upc", "barcode", "code barres", "code barre"),
    "product_id": ("product id", "modele", "model", "reference du modele", "parent sku"),
    "title": ("title", "titre", "name", "nom", "product name", "nom du produit", "designation"),
    "option_label": ("option", "taille", "size", "format", "contenance", "variant", "variante"),
    "cost": ("cost", "cout", "prix d achat", "prix achat", "wholesale price", "prix", "price"),
    "currency": ("currency", "devise"),
    "stock": ("stock", "quantity", "quantite", "qty", "inventory", "in stock", "en stock"),
    "brand": ("brand", "marque"),
    "category": ("category", "categorie"),
    "description": ("description",),
    "material_claim": ("material", "matiere"),
    "finish": ("finish", "finition"),
    "image": ("image", "image url", "photo", "photos", "images"),
}
_YES = {"yes", "oui", "true", "vrai", "in stock", "en stock", "available", "disponible"}
_NO = {"no", "non", "false", "faux", "out of stock", "epuise", "rupture", "rupture de stock"}
_SCIENTIFIC = re.compile(r"\d+([.,]\d+)?E\+\d+", re.IGNORECASE)  # a barcode mangled by Excel
_SYMBOL = re.compile(r"CAD|USD|EUR|€|\$", re.IGNORECASE)


class UnreadableFile(ValueError):
    """The file as a whole cannot be read; the message is one of the codes below."""


@dataclass(frozen=True, slots=True)
class RowError:
    line: int
    code: str
    value: str = ""


@dataclass(slots=True)
class PriceRow:
    """Only what the file says: an absent column or an empty cell is absent from `texts`."""

    line: int
    sku: str
    texts: dict[str, str]
    cost: Decimal | None = None
    currency: str = ""
    in_stock: bool | None = None  # None: the file has no stock column
    quantity: int | None = None
    images: list[str] = field(default_factory=list)


def read_price_file(raw: bytes, currency: str) -> tuple[list[PriceRow], list[RowError]]:
    records = list(_json_records(raw) if raw.lstrip()[:1] in (b"[", b"{") else _csv_records(raw))
    if not records:
        raise UnreadableFile("file_empty")
    if len(records) > MAX_ROWS:
        raise UnreadableFile("file_too_long")
    names = _columns({key for _, record in records for key in record})
    if not ({"sku", "ean"} & names.keys()) or not ({"cost", "stock"} & names.keys()):
        raise UnreadableFile("columns_missing")

    rows: list[PriceRow] = []
    errors: list[RowError] = []
    seen: set[str] = set()
    for line, record in records:
        cells = {name: _text(record.get(header)) for name, header in names.items()}
        if not any(cells.values()):
            continue
        sku = cells.get("sku") or cells.get("ean") or ""
        if not sku:
            errors.append(RowError(line, "missing_sku"))
            continue
        if len(sku) > 100 or len(cells.get("product_id", "")) > 150:
            errors.append(RowError(line, "sku_too_long", sku[:40]))
            continue
        if any(_SCIENTIFIC.fullmatch(cells.get(name, "")) for name in ("sku", "ean")):
            errors.append(RowError(line, "barcode_damaged", sku))
            continue
        if sku in seen:
            errors.append(RowError(line, "duplicate_sku", sku))
            continue
        seen.add(sku)
        row = PriceRow(line, sku, {k: v for k, v in cells.items() if v and k in _TEXTS})
        _numbers(row, cells, currency, errors)
        row.images = (
            re.split(r"[\s|;,]+(?=https?://)", cells["image"]) if cells.get("image") else []
        )
        if any(not re.fullmatch(r"https?://\S{1,490}", url) for url in row.images):
            errors.append(RowError(line, "invalid_image", cells["image"][:60]))
        rows.append(row)
    if not rows and not errors:
        raise UnreadableFile("file_empty")
    return rows, errors


_TEXTS = frozenset(COLUMNS) - {"sku", "cost", "currency", "stock", "image"}


def _numbers(row: PriceRow, cells: Mapping[str, str], default: str, errors: list[RowError]) -> None:
    if "cost" in cells:
        row.currency = (cells.get("currency") or default).upper()
        row.cost, written = _amount(cells["cost"])
        if row.cost is None:
            errors.append(RowError(row.line, "invalid_cost", cells["cost"][:40]))
        elif row.currency not in CURRENCIES or (written and written != row.currency):
            errors.append(RowError(row.line, "invalid_currency", written or row.currency[:10]))
    if "stock" in cells:
        value = cells["stock"]
        words = " ".join(fold(value))
        if count := re.fullmatch(r">?\s*(\d{1,7})(?:[.,]0+)?\+?", value):
            row.quantity = int(count[1])
            row.in_stock = row.quantity > 0
        elif words in _YES | _NO:
            row.in_stock = words in _YES
        else:
            errors.append(RowError(row.line, "invalid_stock", value[:40]))


def _amount(text: str) -> tuple[Decimal | None, str]:
    """(amount or None, currency written in the cell). "1,234" could be 1.23 or 1234: refused."""

    symbols = {s.upper() for s in _SYMBOL.findall(text)} - {"$"}
    written = "EUR" if "€" in symbols else next(iter(symbols), "")
    number = re.sub(r"\s", "", _SYMBOL.sub("", text))
    if not re.fullmatch(r"\d[\d.,]*", number):
        return None, written
    last = max(number.rfind(","), number.rfind("."))
    if last >= 0:
        separator, whole, decimals = number[last], number[:last], number[last + 1 :]
        if separator in whole:  # 1,234,567
            whole, decimals = number, ""
        elif len(decimals) == 3 and whole.strip("0") and not re.search(r"[.,]", whole):
            return None, written
        number = f"{re.sub(r'[.,]', '', whole)}.{decimals or '0'}"
    try:
        amount = Decimal(number).quantize(Decimal("0.01"), ROUND_HALF_UP)
    except InvalidOperation:
        return None, written
    return (amount if 0 < amount < 10**10 else None), written


def _columns(headers: set[str]) -> dict[str, str]:
    """Our name -> the file's header."""

    folded: dict[str, str] = {}
    for header in sorted(headers):
        folded.setdefault(" ".join(fold(header)), header)
    return {
        name: folded[found]
        for name, aliases in COLUMNS.items()
        if (found := next((a for a in aliases if a in folded), None)) is not None
    }


def _text(value: object) -> str:
    if value is None or isinstance(value, dict | list):
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value).strip()


def _csv_records(raw: bytes) -> Iterator[tuple[int, dict[str, Any]]]:
    if b"\0" in raw[:4] and not raw.startswith((b"\xff\xfe", b"\xfe\xff")) or raw[:2] == b"PK":
        raise UnreadableFile("file_unreadable")  # an Excel workbook, not a CSV export
    encodings = ("utf-16",) if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig", "cp1252")
    for encoding in encodings:
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise UnreadableFile("file_unreadable")
    first = next((line for line in text.splitlines() if line.strip()), "")
    delimiter = max(
        ";,\t|", key=lambda d: len(_columns(set(next(csv.reader([first], delimiter=d), []))))
    )
    try:
        reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=delimiter)
        for record in reader:
            extra = record.pop(None, None)
            if extra and any(extra):  # an unquoted separator shifted the cells
                raise UnreadableFile("file_unreadable")
            yield reader.line_num, record
    except csv.Error:
        raise UnreadableFile("file_unreadable") from None


def _json_records(raw: bytes) -> Iterator[tuple[int, dict[str, Any]]]:
    """A list of flat objects, alone or under one key such as "products"."""

    try:
        data = json.loads(raw, parse_int=str, parse_float=lambda s: f"{Decimal(s):.2f}")
    except (ValueError, RecursionError, InvalidOperation):
        raise UnreadableFile("file_unreadable") from None
    if isinstance(data, dict):
        data = next((v for v in data.values() if isinstance(v, list)), None)
    if not isinstance(data, list) or not all(isinstance(record, dict) for record in data):
        raise UnreadableFile("file_unreadable")
    yield from enumerate(data, start=1)
