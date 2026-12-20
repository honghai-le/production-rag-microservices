from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from anthropic.lib.bedrock import AsyncAnthropicBedrockMantle

from src.applications.errors import ConfigUnavailableError
from src.applications.use_cases import PlanTurnUseCase
from src.configs.settings import Settings
from src.domains import EMPTY_FAQ, FaqCatalog, Policy, Scope
from src.domains.prompts import build_system_prompt
from src.infrastructures.configs import (
    AppConfigDocumentLoader,
    DocumentLoader,
    FileDocumentLoader,
    RefreshingSource,
    parse_faq,
    parse_policy,
    parse_scope,
)
from src.infrastructures.llms import ClaudePlanner


@dataclass
class ServerState:
    """Singletons built once at startup; the gRPC counterpart of FastAPI's app.state."""

    settings: Settings
    policy_source: RefreshingSource[Policy]
    scope_source: RefreshingSource[Scope]
    faq_source: RefreshingSource[FaqCatalog]
    claude_client: AsyncAnthropicBedrockMantle
    planner: ClaudePlanner


def _loader(settings: Settings, *, source: str, path: str, profile: str) -> DocumentLoader:
    if source == "appconfig":
        return AppConfigDocumentLoader(
            application=settings.APPCONFIG_APPLICATION,
            environment=settings.APPCONFIG_ENVIRONMENT,
            profile=profile,
            region=settings.AWS_REGION,
        )
    return FileDocumentLoader(path)


async def build_state(settings: Settings) -> ServerState:
    refresh = settings.CONFIG_REFRESH_SECONDS
    policy_source = RefreshingSource(
        _loader(settings, source=settings.POLICY_SOURCE, path=settings.POLICY_FILE, profile=settings.POLICY_PROFILE),
        parse_policy,
        name="routing policy",
        refresh_seconds=refresh,
    )
    scope_source = RefreshingSource(
        _loader(settings, source=settings.SCOPE_SOURCE, path=settings.SCOPE_FILE, profile=settings.SCOPE_PROFILE),
        parse_scope,
        name="scope",
        refresh_seconds=refresh,
    )
    # TODO: a database adapter once the FAQ moves out of config/ (FAQ_SOURCE). Same port.
    faq_source = RefreshingSource(FileDocumentLoader(settings.FAQ_FILE), parse_faq, name="FAQ", refresh_seconds=refresh)

    # Load everything and render the prompt at startup, so a broken file fails the deployment.
    policy = await policy_source.current()
    scope = await scope_source.current()
    if policy is None or scope is None:
        raise ConfigUnavailableError("The routing policy and the scope must load at startup.")
    faq = await faq_source.current() or EMPTY_FAQ
    build_system_prompt(
        scope,
        faq.prompt_entries(date.today()),
        max_questions=settings.MAX_QUESTIONS,
        max_search_queries=policy.max_search_queries,
    )

    claude_client = AsyncAnthropicBedrockMantle(
        aws_region=settings.AWS_REGION,
        max_retries=settings.PLANNER_MAX_RETRIES,
        timeout=settings.PLANNER_TIMEOUT_SECONDS,
    )
    planner = ClaudePlanner(
        claude_client,
        model_id=settings.PLANNER_MODEL_ID,
        effort=settings.PLANNER_EFFORT,
        thinking_display=settings.PLANNER_THINKING_DISPLAY,
        max_tokens=settings.PLANNER_MAX_TOKENS,
    )
    return ServerState(
        settings=settings,
        policy_source=policy_source,
        scope_source=scope_source,
        faq_source=faq_source,
        claude_client=claude_client,
        planner=planner,
    )


async def close_state(state: ServerState) -> None:
    await state.claude_client.close()


def get_plan_turn_use_case(state: ServerState) -> PlanTurnUseCase:
    return PlanTurnUseCase(
        planner=state.planner,
        policy_source=state.policy_source,
        scope_source=state.scope_source,
        faq_source=state.faq_source,
        max_questions=state.settings.MAX_QUESTIONS,
        history_turns=state.settings.HISTORY_TURNS,
    )
