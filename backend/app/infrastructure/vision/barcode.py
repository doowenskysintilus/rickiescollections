"""Reads the barcodes printed on a shopper's photo (EAN, UPC, Code 128, QR and others) and draws
QR codes.

Library: zxing-cpp (Apache 2.0). It runs in this process: no picture leaves the server.
"""

import base64
import io
import warnings

import numpy as np
import zxingcpp
from PIL import Image, ImageOps

_MAX_PIXELS = 50_000_000


def read_codes(content: bytes) -> list[str]:
    """The text of every barcode found, in reading order; empty when none or not a picture."""

    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            picture = Image.open(io.BytesIO(content))
            if picture.width * picture.height > _MAX_PIXELS:
                return []
            gray = ImageOps.exif_transpose(picture).convert("L")
    except Exception:  # a broken or hostile file is simply not a barcode
        return []
    found = []
    for result in zxingcpp.read_barcodes(gray):
        text = result.text.strip()
        if text and text not in found:
            found.append(text[:100])
    return found


def qr_data_uri(text: str) -> str:
    """A PNG of the QR code, ready for an <img>; drawn here so the text goes to no other service."""

    bitmap = zxingcpp.write_barcode(zxingcpp.BarcodeFormat.QRCode, text, 400, 400, quiet_zone=4)
    output = io.BytesIO()
    Image.fromarray(np.asarray(bitmap)).save(output, "PNG")
    return "data:image/png;base64," + base64.b64encode(output.getvalue()).decode("ascii")


def code_forms(code: str) -> set[str]:
    """How the same code may be stored: a UPC-A is an EAN-13 with a leading zero, and so on."""

    forms = {code, code.upper()}
    if code.isdigit():
        digits = code.lstrip("0") or "0"
        forms |= {digits.zfill(n) for n in (8, 12, 13, 14) if len(digits) <= n}
    return forms
