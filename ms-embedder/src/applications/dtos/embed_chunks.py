from __future__ import annotations

from dataclasses import dataclass

from src.domains import ObjectLocation


@dataclass(frozen=True)
class EmbedChunksRequest:
    chunks: ObjectLocation  # chunks JSONL from ms-chunking
    output: ObjectLocation  # vectors JSONL: {"chunk_id", "vector"} per line, in input order


@dataclass(frozen=True)
class EmbedChunksResponse:
    output: ObjectLocation
    embedded: int
    from_cache: int
    model: str
    dimension: int
