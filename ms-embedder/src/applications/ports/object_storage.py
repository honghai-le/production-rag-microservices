from __future__ import annotations

from collections.abc import Iterable
from typing import Any, Protocol

from src.domains import ObjectLocation


class ObjectStoragePort(Protocol):
    def read_jsonl(self, location: ObjectLocation) -> list[dict[str, Any]]:
        """Raise DependencyUnavailableError on failure."""

    def write_jsonl(self, location: ObjectLocation, rows: Iterable[dict[str, Any]]) -> None:
        """Raise DependencyUnavailableError on failure."""
