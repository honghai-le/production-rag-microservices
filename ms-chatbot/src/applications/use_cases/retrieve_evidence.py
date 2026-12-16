"""Use case: queries in, the few best passages out, plus a decision on whether they are enough."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Sequence

from src.applications.ports import KnowledgeIndexPort, QueryEmbedderPort, RerankerPort
from src.domains import Evidence, Passage, UserContext, reciprocal_rank_fusion


class RetrieveEvidenceUseCase:
    def __init__(
        self,
        embedder: QueryEmbedderPort,
        index: KnowledgeIndexPort,
        reranker: RerankerPort,
        *,
        candidates_per_query: int,
        top_n: int,
        min_rerank_score: float,
    ) -> None:
        self._embedder = embedder
        self._index = index
        self._reranker = reranker
        self._candidates = candidates_per_query
        self._top_n = top_n
        self._min_score = min_rerank_score

    async def execute(self, queries: Sequence[str], user: UserContext) -> Evidence:
        vectors = await self._embedder.embed_queries(queries)

        # Hybrid search: BM25 catches exact terms (codes, names), k-NN catches meaning. All searches run at
        # once. The access filter is part of each search, so k-NN never fills its top k with hidden chunks.
        searches: list[Awaitable[list[Passage]]] = []
        for query, vector in zip(queries, vectors, strict=True):
            searches.append(self._index.keyword_search(query, user, size=self._candidates))
            searches.append(self._index.vector_search(vector, user, size=self._candidates))
        results: list[list[Passage]] = await asyncio.gather(*searches)

        by_id = {hit.chunk_id: hit for hits in results for hit in hits}
        fused = [by_id[chunk_id] for chunk_id in reciprocal_rank_fusion([[h.chunk_id for h in r] for r in results])]
        # TODO: rerank against each query and merge, instead of the joined queries.
        best = await self._reranker.rerank(" ".join(queries), fused[: self._candidates], top_n=self._top_n)

        sufficient = bool(best) and best[0].score >= self._min_score
        # TODO: cache the index version for a minute instead of asking on every question.
        return Evidence(passages=tuple(best), sufficient=sufficient, index_version=await self._index.index_version())
