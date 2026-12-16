"""Clients built once per Lambda execution environment (at the first invocation) and reused after."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from anthropic.lib.bedrock import AnthropicBedrockMantle

from src.applications.use_cases import ProcessFileUseCase
from src.configs.settings import Settings, get_settings
from src.infrastructures.llms import ClaudeVisionModel
from src.infrastructures.loaders import PdfiumPageLoader
from src.infrastructures.ocr import TextractFallbackOcr
from src.infrastructures.storages import S3ObjectStorage


@dataclass(frozen=True)
class LambdaState:
    settings: Settings
    storage: S3ObjectStorage
    loader: PdfiumPageLoader
    vision: ClaudeVisionModel
    fallback: TextractFallbackOcr | None


@lru_cache(maxsize=1)
def get_state() -> LambdaState:
    settings = get_settings()
    client = AnthropicBedrockMantle(
        aws_region=settings.AWS_REGION, max_retries=settings.MAX_RETRIES, timeout=settings.OCR_TIMEOUT_SECONDS
    )
    return LambdaState(
        settings=settings,
        storage=S3ObjectStorage(region=settings.AWS_REGION),
        loader=PdfiumPageLoader(dpi=settings.RENDER_DPI, max_pages=settings.MAX_PAGES),
        vision=ClaudeVisionModel(
            client,
            model_id=settings.OCR_MODEL_ID,
            effort=settings.OCR_EFFORT,
            max_tokens=settings.OCR_MAX_TOKENS,
        ),
        fallback=TextractFallbackOcr(region=settings.AWS_REGION) if settings.OCR_FALLBACK == "textract" else None,
    )


def get_process_file_use_case(state: LambdaState) -> ProcessFileUseCase:
    return ProcessFileUseCase(
        state.storage,
        state.loader,
        state.vision,
        state.fallback,
        page_concurrency=state.settings.PAGE_CONCURRENCY,
    )
