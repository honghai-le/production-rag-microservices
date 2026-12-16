from __future__ import annotations

from dataclasses import dataclass

from src.domains import ObjectLocation


@dataclass(frozen=True)
class ChunkDocumentRequest:
    document: ObjectLocation  # canonical document JSON (ms-parser, with ms-ocr pages merged)
    output: ObjectLocation  # chunks JSONL


@dataclass(frozen=True)
class ChunkDocumentResponse:
    output: ObjectLocation
    chunks: int
    strategy_version: str
