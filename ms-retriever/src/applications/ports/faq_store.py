from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from src.domains import FaqEntry


@dataclass(frozen=True)
class StoredFaqEntry:
    entry: FaqEntry
    catalog_version: str


class FaqStorePort(Protocol):
    """Approved FAQ answers. The bundled config/faq.yaml for now; a database later."""

    async def find(self, entry_id: str) -> StoredFaqEntry | None: ...
