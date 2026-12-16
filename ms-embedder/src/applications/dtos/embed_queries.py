from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EmbedQueriesRequest:
    texts: tuple[str, ...]


@dataclass(frozen=True)
class EmbedQueriesResponse:
    vectors: tuple[list[float], ...]  # same order as the texts
    model: str
    dimension: int
