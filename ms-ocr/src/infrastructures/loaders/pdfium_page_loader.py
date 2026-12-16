"""PageLoaderPort adapter: renders PDF pages with pypdfium2 (wheels, no system packages) and passes images through."""

from __future__ import annotations

import io
from collections.abc import Sequence

import pypdfium2 as pdfium

from src.applications.errors import DocumentTooLargeError
from src.domains import PageImage


class PdfiumPageLoader:
    def __init__(self, *, dpi: int, max_pages: int) -> None:
        self._scale = dpi / 72  # PDF user space is 72 units per inch
        self._max_pages = max_pages

    def load(self, data: bytes, media_type: str, pages: Sequence[int]) -> list[PageImage]:
        if media_type != "application/pdf":
            # TODO: normalize orientation (EXIF), split multi-page TIFF, shrink to the model's image limit.
            return [PageImage(page=1, media_type=media_type, data=data)]

        pdf = pdfium.PdfDocument(data)
        numbers = list(pages) or list(range(1, len(pdf) + 1))
        if len(numbers) > self._max_pages:
            raise DocumentTooLargeError(
                "The file has too many pages for OCR.", detail={"pages": len(numbers), "limit": self._max_pages}
            )

        images = []
        for number in numbers:
            # TODO: check render() and to_pil() against the pypdfium2 5.x API.
            bitmap = pdf[number - 1].render(scale=self._scale)
            buffer = io.BytesIO()
            bitmap.to_pil().save(buffer, format="PNG")
            images.append(PageImage(page=number, media_type="image/png", data=buffer.getvalue()))
        return images
