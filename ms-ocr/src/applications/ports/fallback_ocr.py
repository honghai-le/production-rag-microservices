from __future__ import annotations

from typing import Protocol

from src.domains import PageImage


class FallbackOcrPort(Protocol):
    def read_page(self, image: PageImage) -> str:
        """The page as Markdown, in the same shape as the vision model's."""
