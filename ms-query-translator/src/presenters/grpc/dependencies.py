from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from anthropic.lib.bedrock import AsyncAnthropicBedrockMantle

from src.applications.errors import ConfigUnavailableError
from src.applications.use_cases import TranslateQueryUseCase
from src.configs.settings import Settings
from src.domains import EMPTY_FAQ, FaqCatalog, Scope
from src.domains.prompts import build_system_prompt
from src.infrastructures.configs import (
    AppConfigDocumentLoader,
    DocumentLoader,
    FileDocumentLoader,
    RefreshingSource,
    parse_faq,
    parse_scope,
)
from src.infrastructures.llms import ClaudeTranslationModel


@dataclass
class ServerState:
    """Singletons built once at startup; the gRPC counterpart of FastAPI's app.state."""

    settings: Settings
    claude_client: AsyncAnthropicBedrockMantle
    translation_model: ClaudeTranslationModel
    scope_source: RefreshingSource[Scope]
    faq_source: RefreshingSource[FaqCatalog]


async def build_state(settings: Settings) -> ServerState:
    scope_loader: DocumentLoader
    if settings.SCOPE_SOURCE == "appconfig":
        scope_loader = AppConfigDocumentLoader(
            application=settings.APPCONFIG_APPLICATION,
            environment=settings.APPCONFIG_ENVIRONMENT,
            profile=settings.SCOPE_PROFILE,
            region=settings.AWS_REGION,
        )
    else:
        scope_loader = FileDocumentLoader(settings.SCOPE_FILE)
    scope_source = RefreshingSource(
        scope_loader, parse_scope, name="scope", refresh_seconds=settings.CONFIG_REFRESH_SECONDS
    )
    # TODO: a database adapter behind FaqSourcePort once the FAQ moves out of the repository.
    faq_source = RefreshingSource(
        FileDocumentLoader(settings.FAQ_FILE), parse_faq, name="FAQ", refresh_seconds=settings.CONFIG_REFRESH_SECONDS
    )

    # Load both and render the prompt once at startup: a broken file or a placeholder without a
    # value fails the deployment instead of the first user.
    scope = await scope_source.current()
    if scope is None:
        raise ConfigUnavailableError("No assistant scope could be loaded.")
    faq = await faq_source.current() or EMPTY_FAQ
    build_system_prompt(scope, faq.prompt_entries(date.today()), max_queries=settings.MAX_QUERIES)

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
    return ServerState(
        settings=settings,
        claude_client=claude_client,
        translation_model=translation_model,
        scope_source=scope_source,
        faq_source=faq_source,
    )


async def close_state(state: ServerState) -> None:
    await state.claude_client.close()


def get_translate_query_use_case(state: ServerState) -> TranslateQueryUseCase:
    return TranslateQueryUseCase(
        translation_model=state.translation_model,
        scope_source=state.scope_source,
        faq_source=state.faq_source,
        max_queries=state.settings.MAX_QUERIES,
        history_turns=state.settings.HISTORY_TURNS,
    )
