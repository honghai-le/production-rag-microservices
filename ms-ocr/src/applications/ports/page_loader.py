from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from src.domains import PageImage


class PageLoaderPort(Protocol):
    def load(self, data: bytes, media_type: str, pages: Sequence[int]) -> list[PageImage]:
        """One image per requested page (every page when empty). Raise DocumentTooLargeError."""
