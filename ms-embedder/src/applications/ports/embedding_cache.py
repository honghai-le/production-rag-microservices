from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Protocol

from src.domains import Embedding


class EmbeddingCachePort(Protocol):
    """Keyed by model, dimension and chunk id: a content-hash chunk id means unchanged text is never re-embedded."""

    def get_many(self, keys: Sequence[str]) -> dict[str, list[float]]: ...

    def put_many(self, embeddings: Iterable[Embedding]) -> None: ...
