"""Finds products that look like a shopper's photo. The photo itself is never stored."""

import logging
import time
from pathlib import Path

from app.application.interfaces.unit_of_work import UnitOfWorkFactory
from app.application.services.catalog_service import product_view
from app.application.services.media_service import IMAGE_LIMIT, MEDIA_URL_PREFIX, sniff
from app.core.exceptions.errors import ApplicationError
from app.infrastructure.persistence.models.catalog import ProductImage
from app.infrastructure.storage.media_store import MediaStore
from app.infrastructure.vision.barcode import code_forms, read_codes
from app.infrastructure.vision.encoder import ImageEncoder, similarities
from app.infrastructure.vision.remote_image import fetch_image

logger = logging.getLogger(__name__)

# Measured on the demo catalog: a photo of a product scores 0.56 or more (0.46 once, dark and
# blurred), a phone 0.40 or less, 0.47 when held in front of a person (hair looks like wigs).
MINIMUM_SIMILARITY = 0.50
# Next to a clear match, distant look-alikes are only noise.
SHARE_OF_BEST = 0.55
MAX_RESULTS = 12
# The scheduled job answers over HTTP: stop well before the server's 90 second limit.
INDEX_SECONDS = 50


class PhotoSearchService:
    def __init__(
        self, uow_factory: UnitOfWorkFactory, store: MediaStore, encoder: ImageEncoder
    ) -> None:
        self._uow = uow_factory
        self._store = store
        self._encoder = encoder

    def search(self, content: bytes, currency: str) -> dict[str, object]:
        found = sniff(content[:16])
        picture = bool(found and found[0] == "IMAGE")
        # A readable barcode names the article: no need to compare looks.
        codes = read_codes(content) if picture else []
        if codes:
            found_by_code = self.by_codes(codes, currency)
            if found_by_code["items"]:
                return found_by_code
        vector = self._encoder.embed(content) if picture else None
        if vector is None:
            raise ApplicationError(
                "unsupported_photo", "Use a JPEG, PNG or WebP photo.", status_code=415
            )
        with self._uow() as uow:
            # shortcut: compares every published photo, use a vector index beyond ~50,000 photos
            rows = uow.catalog.published_image_vectors()
            scores = similarities(vector, [v for _, v in rows])
            floor = max(MINIMUM_SIMILARITY, SHARE_OF_BEST * max(scores, default=0.0))
            best: dict[int, float] = {}
            for (product_id, _), score in zip(rows, scores, strict=True):
                if score >= floor:
                    best[product_id] = max(score, best.get(product_id, 0.0))
            ranked = sorted(best, key=lambda i: best[i], reverse=True)[:MAX_RESULTS]
            products = {p.id: p for p in uow.catalog.published_by_ids(ranked)}
            items = [product_view(uow, products[i], currency) for i in ranked]
            return {"items": items, "barcode": None}

    def by_codes(self, codes: list[str], currency: str) -> dict[str, object]:
        """Articles whose barcode or SKU is one of the codes read, by the camera or a photo."""

        with self._uow() as uow:
            matched = uow.catalog.published_by_code(set().union(*(code_forms(c) for c in codes)))
            items = [product_view(uow, p, currency) for p in matched[:MAX_RESULTS]]
            return {"items": items, "barcode": codes[0] if items else None}

    def index_missing(self) -> int:
        """Prepare photos added before this feature, or imported from a supplier."""

        deadline = time.monotonic() + INDEX_SECONDS
        with self._uow() as uow:
            waiting = uow.catalog.images_without_vector()
        done = 0
        for image_id, url in waiting:
            if time.monotonic() > deadline:
                break
            try:
                content = (
                    self._store.read(Path(url).name)
                    if url.startswith(MEDIA_URL_PREFIX)
                    else fetch_image(url, IMAGE_LIMIT)
                )
            except Exception as exc:  # storage or network trouble: the next run tries again
                logger.warning("photo %s not indexed: %s", image_id, type(exc).__name__)
                continue
            vector = self._encoder.embed(content) if content else None
            with self._uow() as uow:
                image = uow.get(ProductImage, image_id)
                if image is not None:
                    image.vector = vector or b""  # empty: unreadable, do not try again
                    done += 1
        return done
