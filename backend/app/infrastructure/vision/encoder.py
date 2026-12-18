"""Turns a picture into a vector; pictures that look alike have close vectors.

Model: DINOv2 small (Meta, Apache 2.0), 8-bit ONNX export by Xenova, revision
c2bb04a51fab207c420665f1946016107bffc701. It runs in this process: no picture leaves the server.
"""

import io
import threading
import warnings
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageOps

_MODEL = Path(__file__).with_name("dinov2-small-int8.onnx")
_DIMENSIONS = 384
_SIDE = 224
_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
_MAX_PIXELS = 50_000_000


class ImageEncoder:
    def __init__(self) -> None:
        self._session: Any = None
        # One picture at a time keeps memory flat on a small server.
        self._lock = threading.Lock()

    def embed(self, content: bytes) -> bytes | None:
        """The stored form of a picture's vector, or None when it cannot be decoded."""

        pixels = _pixels(content)
        if pixels is None:
            return None
        with self._lock:
            if self._session is None:
                self._session = _load()
            output = self._session.run(None, {"pixel_values": pixels})[0]
        vector = output[0, 0]
        return bytes((vector / np.linalg.norm(vector)).astype("<f2").tobytes())


def similarities(query: bytes, stored: list[bytes]) -> list[float]:
    """Cosine similarity of one picture with each stored one: 1 is identical."""

    table = np.frombuffer(b"".join(stored), dtype="<f2").reshape(-1, _DIMENSIONS)
    scores = table.astype(np.float32) @ np.frombuffer(query, dtype="<f2").astype(np.float32)
    return [float(score) for score in scores]


def _load() -> Any:
    # Loaded at the first picture, so processes that never compare one stay light.
    import onnxruntime  # noqa: PLC0415

    options = onnxruntime.SessionOptions()
    options.intra_op_num_threads = 1
    options.enable_cpu_mem_arena = False
    return onnxruntime.InferenceSession(str(_MODEL), options, providers=["CPUExecutionProvider"])


def _pixels(content: bytes) -> Any:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            picture = Image.open(io.BytesIO(content), formats=("JPEG", "PNG", "WEBP"))
        # The size comes from the header: refuse before decoding a huge picture.
        if picture.width * picture.height > _MAX_PIXELS:
            return None
        picture.draft("RGB", (_SIDE * 2, _SIDE * 2))
        upright = ImageOps.exif_transpose(picture).convert("RGB")
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return None
    square = ImageOps.fit(upright, (_SIDE, _SIDE), Image.Resampling.BICUBIC)
    scaled = (np.asarray(square, dtype=np.float32) / 255 - _MEAN) / _STD
    return scaled.transpose(2, 0, 1)[None]
