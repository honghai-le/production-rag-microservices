"""FaqStorePort adapter: the bundled config/faq.yaml, reloaded every CONFIG_REFRESH_SECONDS.

TODO: a database adapter (one row per entry, looked up by id) replaces this one later.
"""

from __future__ import annotations

from src.applications.errors import ConfigUnavailableError
from src.applications.ports import StoredFaqEntry
from src.domains import FaqCatalog
from src.infrastructures.configs import RefreshingSource


class FileFaqStore:
    def __init__(self, source: RefreshingSource[FaqCatalog]) -> None:
        self._source = source

    async def find(self, entry_id: str) -> StoredFaqEntry | None:
        catalog = await self._source.current()
        if catalog is None:
            raise ConfigUnavailableError("The FAQ has not been loaded.")
        entry = catalog.find(entry_id)
        return None if entry is None else StoredFaqEntry(entry=entry, catalog_version=catalog.version)
