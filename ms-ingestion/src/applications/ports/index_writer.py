from __future__ import annotations

from collections.abc import Iterable
from typing import Any, Protocol


class IndexWriterPort(Protocol):
    """The knowledge index, through its write alias. Raise DependencyUnavailableError on failure."""

    def bulk_index(self, documents: Iterable[dict[str, Any]]) -> int:
        """Documents written. Any document that fails makes the whole call fail (the step is retried)."""

    def set_status(self, document_id: str, version: str, status: str) -> int:
        """Chunks updated."""

    def delete_version(self, document_id: str, version: str) -> int:
        """Chunks deleted."""
