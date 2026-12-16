"""Entities of the embedder. No third-party imports."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class InputType(StrEnum):
    """Cohere embeds documents and queries differently; using the wrong one hurts retrieval."""

    SEARCH_DOCUMENT = "search_document"  # chunks, at ingestion
    SEARCH_QUERY = "search_query"  # questions, at serving


@dataclass(frozen=True)
class ObjectLocation:
    bucket: str
    key: str


@dataclass(frozen=True)
class EmbeddingInput:
    key: str  # chunk_id, or the position of a query
    text: str
    image_uri: str | None = None  # figures: embedded together with the text


@dataclass(frozen=True)
class Embedding:
    key: str
    vector: list[float]
