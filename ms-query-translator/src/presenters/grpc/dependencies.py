from __future__ import annotations

from dataclasses import dataclass

from anthropic.lib.bedrock import AsyncAnthropicBedrockMantle

from src.applications.use_cases import TranslateQueryUseCase
from src.configs.settings import Settings
from src.infrastructures.llms import ClaudeTranslationModel


@dataclass
class ServerState:
    """Singletons built once at startup; the gRPC counterpart of FastAPI's app.state."""

    settings: Settings
    claude_client: AsyncAnthropicBedrockMantle
    translation_model: ClaudeTranslationModel


async def build_state(settings: Settings) -> ServerState:
    claude_client = AsyncAnthropicBedrockMantle(
        aws_region=settings.AWS_REGION,
        max_retries=settings.MAX_RETRIES,
        timeout=settings.REQUEST_TIMEOUT_SECONDS,
    )
    translation_model = ClaudeTranslationModel(
        claude_client,
        model_id=settings.TRANSLATOR_MODEL_ID,
        effort=settings.TRANSLATOR_EFFORT,
        max_tokens=settings.TRANSLATOR_MAX_TOKENS,
    )
    return ServerState(settings=settings, claude_client=claude_client, translation_model=translation_model)


async def close_state(state: ServerState) -> None:
    await state.claude_client.close()


def get_translate_query_use_case(state: ServerState) -> TranslateQueryUseCase:
    return TranslateQueryUseCase(
        translation_model=state.translation_model,
        max_queries=state.settings.MAX_QUERIES,
        history_turns=state.settings.HISTORY_TURNS,
    )
