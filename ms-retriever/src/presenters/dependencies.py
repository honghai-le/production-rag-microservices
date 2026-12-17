"""Singletons shared by both presenters: gRPC (server.py) and MCP (src/presenters/mcp/app.py).

Each presenter runs in its own ECS service from the same image, and builds this state once.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from opensearchpy import AsyncOpenSearch

from src.applications.errors import ConfigUnavailableError
from src.applications.use_cases import GetFaqAnswerUseCase, RetrieveEvidenceUseCase
from src.configs.settings import Settings
from src.domains import FaqCatalog
from src.infrastructures.configs import FileDocumentLoader, RefreshingSource
from src.infrastructures.embedders import LambdaQueryEmbedder
from src.infrastructures.faq import FileFaqStore, parse_faq
from src.infrastructures.search import CohereReranker, OpenSearchKnowledgeIndex, create_opensearch_client


@dataclass
class ServerState:
    settings: Settings
    opensearch: AsyncOpenSearch
    embedder: LambdaQueryEmbedder
    index: OpenSearchKnowledgeIndex
    reranker: CohereReranker
    faq_store: FileFaqStore


async def build_state(settings: Settings) -> ServerState:
    faq_source: RefreshingSource[FaqCatalog] = RefreshingSource(
        FileDocumentLoader(settings.FAQ_FILE),
        parse_faq,
        name="FAQ",
        refresh_seconds=settings.CONFIG_REFRESH_SECONDS,
    )
    if await faq_source.current() is None:  # a broken file fails the deployment, not a user's question
        raise ConfigUnavailableError("The FAQ must load at startup.")
    opensearch = create_opensearch_client(settings.OPENSEARCH_HOST, region=settings.AWS_REGION)
    return ServerState(
        settings=settings,
        opensearch=opensearch,
        embedder=LambdaQueryEmbedder(settings.EMBEDDER_FUNCTION_NAME, region=settings.AWS_REGION),
        index=OpenSearchKnowledgeIndex(
            opensearch,
            alias=settings.OPENSEARCH_INDEX_ALIAS,
            version_cache_seconds=settings.INDEX_VERSION_CACHE_SECONDS,
        ),
        reranker=CohereReranker(settings.RERANK_MODEL_ID, region=settings.AWS_REGION),
        faq_store=FileFaqStore(faq_source),
    )


async def close_state(state: ServerState) -> None:
    await asyncio.gather(state.opensearch.close())


def get_retrieve_evidence_use_case(state: ServerState) -> RetrieveEvidenceUseCase:
    settings = state.settings
    return RetrieveEvidenceUseCase(
        embedder=state.embedder,
        index=state.index,
        reranker=state.reranker,
        max_queries=settings.MAX_QUERIES,
        candidates_per_query=settings.CANDIDATES_PER_QUERY,
        top_n=settings.RERANK_TOP_N,
        max_top_n=settings.MAX_TOP_N,
        min_rerank_score=settings.MIN_RERANK_SCORE,
        min_passage_score=settings.MIN_PASSAGE_SCORE,
    )


def get_faq_answer_use_case(state: ServerState) -> GetFaqAnswerUseCase:
    return GetFaqAnswerUseCase(faq_store=state.faq_store)
