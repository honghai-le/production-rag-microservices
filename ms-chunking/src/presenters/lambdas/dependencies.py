"""Clients built once per Lambda execution environment (at the first invocation) and reused after."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from src.applications.use_cases import ChunkDocumentUseCase
from src.configs.settings import Settings, get_settings
from src.domains import ChunkingConfig
from src.infrastructures.storages import S3ObjectStorage
from src.infrastructures.tokenizers import EstimatedTokenCounter


@dataclass(frozen=True)
class LambdaState:
    settings: Settings
    storage: S3ObjectStorage
    tokens: EstimatedTokenCounter


@lru_cache(maxsize=1)
def get_state() -> LambdaState:
    settings = get_settings()
    return LambdaState(
        settings=settings, storage=S3ObjectStorage(region=settings.AWS_REGION), tokens=EstimatedTokenCounter()
    )


def get_chunk_document_use_case(state: LambdaState) -> ChunkDocumentUseCase:
    settings = state.settings
    config = ChunkingConfig(
        target_tokens=settings.TARGET_TOKENS,
        overlap_tokens=settings.OVERLAP_TOKENS,
        min_tokens=settings.MIN_TOKENS,
        parent_child=settings.PARENT_CHILD,
        parent_max_tokens=settings.PARENT_MAX_TOKENS,
        strategy_version=settings.STRATEGY_VERSION,
    )
    return ChunkDocumentUseCase(state.storage, state.tokens, config)
