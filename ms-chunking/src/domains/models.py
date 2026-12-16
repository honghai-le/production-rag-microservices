"""Entities of the chunker. No third-party imports. The chunk shape is listed in the README."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class ContentType(StrEnum):
    TEXT = "text"
    TABLE = "table"
    FIGURE = "figure"


@dataclass(frozen=True)
class ObjectLocation:
    bucket: str
    key: str


@dataclass(frozen=True)
class ChunkingConfig:
    target_tokens: int
    overlap_tokens: int
    min_tokens: int
    parent_child: bool
    parent_max_tokens: int
    strategy_version: str


@dataclass(frozen=True)
class Section:
    """Consecutive blocks under one heading: the unit text is split inside, never across."""

    section_path: tuple[str, ...]
    blocks: tuple[dict[str, Any], ...]


@dataclass(frozen=True)
class Chunk:
    chunk_id: str
    document_id: str
    document_version: str
    chunk_index: int
    content_type: ContentType
    text: str
    context_header: str  # "Title > Section > Subsection", embedded with the text
    section_path: tuple[str, ...]
    page_start: int
    page_end: int
    token_count: int
    metadata: dict[str, Any]  # access and citation fields, copied to every chunk
    parent_id: str | None = None
    image_uri: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)
