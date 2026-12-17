from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from src.domains import Passage, UserContext


class QueryEmbedderPort(Protocol):
    async def embed_queries(self, queries: Sequence[str]) -> list[list[float]]: ...


class KnowledgeIndexPort(Protocol):
    """Every search applies the user's access filter inside the search itself."""

    async def keyword_search(self, query: str, user: UserContext, *, size: int) -> list[Passage]: ...

    async def vector_search(self, vector: list[float], user: UserContext, *, size: int) -> list[Passage]: ...

    async def index_version(self) -> str:
        """The concrete index behind the live alias, e.g. knowledge-v7."""


class RerankerPort(Protocol):
    async def rerank(self, query: str, passages: Sequence[Passage], *, top_n: int) -> list[Passage]:
        """Passages best first, with score set to the rerank relevance score."""
