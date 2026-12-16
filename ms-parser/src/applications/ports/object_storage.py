from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol

from src.domains import ObjectLocation


class ObjectStoragePort(Protocol):
    def download(self, location: ObjectLocation, target: Path) -> int:
        """Write the object to target and return its size in bytes. Raise DependencyUnavailableError."""

    def write_json(self, location: ObjectLocation, document: dict[str, Any]) -> None:
        """Raise DependencyUnavailableError on failure."""
