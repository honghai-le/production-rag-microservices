"""Use case: search queries in, the best passages for each out, and whether each query is covered."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Sequence

from src.applications.dtos import RetrieveEvidenceRequest
from src.applications.errors import InvalidInputError
from src.applications.ports import KnowledgeIndexPort, QueryEmbedderPort, RerankerPort
from src.domains import Evidence, Passage, QueryCoverage, merge_ranked, reciprocal_rank_fusion


class RetrieveEvidenceUseCase:
    def __init__(
        self,
        embedder: QueryEmbedderPort,
        index: KnowledgeIndexPort,
        reranker: RerankerPort,
        *,
        max_queries: int,
        candidates_per_query: int,
        top_n: int,
        max_top_n: int,
        min_rerank_score: float,
        min_passage_score: float,
    ) -> None:
        self._embedder = embedder
        self._index = index
        self._reranker = reranker
        self._max_queries = max_queries
        self._candidates = candidates_per_query
        self._top_n = top_n
        self._max_top_n = max_top_n
        self._min_score = min_rerank_score
        self._min_passage_score = min_passage_score

    async def execute(self, request: RetrieveEvidenceRequest) -> Evidence:
        queries = self._clean(request.queries)
        top_n = min(request.top_n or self._top_n, self._max_top_n)
        user = request.user
        vectors = await self._embedder.embed_queries(queries)

        # Hybrid search: BM25 catches exact terms (codes, names), k-NN catches meaning. Every search
        # of every query runs at once. The access filter is part of each search, so k-NN never
        # fills its top k with chunks the user may not read.
        searches: list[Awaitable[list[Passage]]] = []
        for query, vector in zip(queries, vectors, strict=True):
            searches.append(self._index.keyword_search(query, user, size=self._candidates))
            searches.append(self._index.vector_search(vector, user, size=self._candidates))
        results: list[list[Passage]] = await asyncio.gather(*searches)
        candidates = [self._fuse(results[2 * i], results[2 * i + 1]) for i in range(len(queries))]

        # Rerank each query's candidates against that query alone: a passage that answers one side
        # of a comparison scores low against all the queries joined together.
        reranked = await asyncio.gather(
            *(self._reranker.rerank(q, c, top_n=top_n) for q, c in zip(queries, candidates, strict=True))
        )
        kept = [[p for p in ranked if p.score >= self._min_passage_score] for ranked in reranked]
        coverage = tuple(
            QueryCoverage(
                query=query,
                best_score=ranked[0].score if ranked else 0.0,
                sufficient=bool(ranked) and ranked[0].score >= self._min_score,
            )
            for query, ranked in zip(queries, kept, strict=True)
        )
        return Evidence(
            passages=merge_ranked(kept, top_n=top_n),
            coverage=coverage,
            sufficient=all(c.sufficient for c in coverage),
            index_version=await self._index.index_version(),
        )

    def _fuse(self, keyword: Sequence[Passage], vector: Sequence[Passage]) -> list[Passage]:
        by_id = {hit.chunk_id: hit for hit in (*keyword, *vector)}
        ranked = reciprocal_rank_fusion([[h.chunk_id for h in keyword], [h.chunk_id for h in vector]])
        return [by_id[chunk_id] for chunk_id in ranked[: self._candidates]]

    def _clean(self, queries: Sequence[str]) -> tuple[str, ...]:
        cleaned: dict[str, str] = {}
        for query in queries:
            text = " ".join(query.split())
            if text:
                cleaned.setdefault(text.casefold(), text)
        if not 1 <= len(cleaned) <= self._max_queries:
            raise InvalidInputError(f"Send between 1 and {self._max_queries} non-empty queries.")
        return tuple(cleaned.values())
