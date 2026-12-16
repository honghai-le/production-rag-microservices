from __future__ import annotations

from collections.abc import Iterable
from typing import Any, Protocol

from src.domains import Chunk, ObjectLocation


class ObjectStoragePort(Protocol):
    def read_json(self, location: ObjectLocation) -> dict[str, Any]:
        """Raise DependencyUnavailableError on failure."""

    def write_jsonl(self, location: ObjectLocation, chunks: Iterable[Chunk]) -> None:
        """One chunk per line. Raise DependencyUnavailableError on failure."""
