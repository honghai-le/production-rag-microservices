from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Protocol

from src.domains import ObjectLocation


@dataclass(frozen=True)
class PresignedUpload:
    url: str
    fields: dict[str, str]


class ObjectStoragePort(Protocol):
    """Every method raises DependencyUnavailableError when storage fails."""

    def presigned_upload(self, location: ObjectLocation, *, max_bytes: int, expires_in: int) -> PresignedUpload:
        """A presigned POST: its policy enforces max_bytes, which a presigned PUT cannot."""

    def copy(self, source: ObjectLocation, target: ObjectLocation) -> None: ...

    def move(self, source: ObjectLocation, target: ObjectLocation) -> None: ...

    def sha256(self, location: ObjectLocation) -> str:
        """Hex digest of the object's bytes, streamed."""

    def read_json(self, location: ObjectLocation) -> dict[str, Any]: ...

    def read_jsonl(self, location: ObjectLocation) -> list[dict[str, Any]]: ...

    def write_json(self, location: ObjectLocation, document: dict[str, Any]) -> None: ...

    def write_jsonl(self, location: ObjectLocation, rows: Iterable[dict[str, Any]]) -> None: ...
