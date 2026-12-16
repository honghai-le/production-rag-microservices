"""Clients built once per Lambda execution environment (at the first invocation) and reused after."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from src.applications.use_cases import EmbedChunksUseCase, EmbedQueriesUseCase
from src.configs.settings import Settings, get_settings
from src.infrastructures.caches import DynamoDbEmbeddingCache
from src.infrastructures.embeddings import CohereEmbeddingModel
from src.infrastructures.storages import S3ObjectStorage


@dataclass(frozen=True)
class LambdaState:
    settings: Settings
    model: CohereEmbeddingModel
    cache: DynamoDbEmbeddingCache | None
    storage: S3ObjectStorage


@lru_cache(maxsize=1)
def get_state() -> LambdaState:
    settings = get_settings()
    cache = (
        DynamoDbEmbeddingCache(
            settings.CACHE_TABLE,
            region=settings.AWS_REGION,
            model_id=settings.EMBED_MODEL_ID,
            dimension=settings.EMBED_DIMENSION,
            ttl_days=settings.CACHE_TTL_DAYS,
        )
        if settings.CACHE_TABLE
        else None
    )
    return LambdaState(
        settings=settings,
        model=CohereEmbeddingModel(
            model_id=settings.EMBED_MODEL_ID,
            dimension=settings.EMBED_DIMENSION,
            region=settings.AWS_REGION,
            max_retries=settings.MAX_RETRIES,
        ),
        cache=cache,
        storage=S3ObjectStorage(region=settings.AWS_REGION),
    )


def get_embed_queries_use_case(state: LambdaState) -> EmbedQueriesUseCase:
    return EmbedQueriesUseCase(state.model, max_texts=state.settings.MAX_QUERY_TEXTS)


def get_embed_chunks_use_case(state: LambdaState) -> EmbedChunksUseCase:
    return EmbedChunksUseCase(state.model, state.cache, state.storage, batch_size=state.settings.BATCH_SIZE)
