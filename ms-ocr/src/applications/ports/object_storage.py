from __future__ import annotations

from typing import Any, Protocol

from src.domains import ObjectLocation


class ObjectStoragePort(Protocol):
    def read(self, location: ObjectLocation) -> bytes:
        """Raise DependencyUnavailableError on failure."""

    def write_json(self, location: ObjectLocation, document: dict[str, Any]) -> None:
        """Raise DependencyUnavailableError on failure."""
