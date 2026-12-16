from __future__ import annotations

from typing import Protocol

from src.domains import PageImage


class VisionModelPort(Protocol):
    @property
    def model_id(self) -> str: ...

    def read_page(self, image: PageImage) -> str:
        """The page as Markdown. Raise VisionModelError on failure or refusal."""
