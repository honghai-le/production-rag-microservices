from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.domains import FileKind, ObjectLocation


@dataclass(frozen=True)
class ParseFileRequest:
    document_id: str
    document_version: str
    source: ObjectLocation
    filename: str  # as uploaded; its extension helps detect the kind
    output: ObjectLocation  # where the canonical document is written
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ParseFileResponse:
    output: ObjectLocation
    kind: FileKind
    pages: int
    pages_for_ocr: tuple[int, ...]  # ms-ingestion sends these to ms-ocr and merges the result
