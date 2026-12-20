from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date

from anthropic import BetaRefusalFallbackMiddleware
from anthropic.lib.bedrock import AsyncAnthropicBedrockMantle
from anthropic.types.beta import BetaFallbackParam

from src.applications.errors import ApplicationError, ConfigUnavailableError
from src.applications.ports import PlannerPort
from src.applications.use_cases import PlanTurnUseCase
from src.configs.settings import Settings
from src.domains import EMPTY_FAQ, FaqCatalog, FeatureFlags, PlannerStrategy, Policy, Scope
from src.domains.prompts import build_system_prompt
from src.infrastructures.configs import (
    AppConfigDocumentLoader,
    DocumentLoader,
    FileDocumentLoader,
    RefreshingSource,
    parse_faq,
    parse_feature_flags,
    parse_policy,
    parse_scope,
)
from src.infrastructures.grpc_clients import GrpcKnowledgeProbe
from src.infrastructures.llms import ClaudeAgentPlanner, ClaudePlanner

logger = logging.getLogger(__name__)


@dataclass
class ServerState:
    """Singletons built once at startup; the gRPC counterpart of FastAPI's app.state."""

    settings: Settings
    policy_source: RefreshingSource[Policy]
    scope_source: RefreshingSource[Scope]
    faq_source: RefreshingSource[FaqCatalog]
    flag_source: RefreshingSource[FeatureFlags] | None  # None: PLANNER_STRATEGY decides
    claude_clients: tuple[AsyncAnthropicBedrockMantle, ...]
    # Both strategies are always built, so a flag can switch them per turn without a restart.
    planners: dict[PlannerStrategy, PlannerPort]
    knowledge_probe: GrpcKnowledgeProbe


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
    single_client, single = _single_planner(settings)
    agent_client, agent = _agent_planner(settings)
    planners: dict[PlannerStrategy, PlannerPort] = {PlannerStrategy.SINGLE: single, PlannerStrategy.AGENT: agent}
    for planner in planners.values():
        build_system_prompt(
            scope,
            faq.prompt_entries(date.today()),
            max_questions=settings.MAX_QUESTIONS,
            max_search_queries=policy.max_search_queries,
            lookup_rounds=planner.lookup_rounds,
        )
    flag_source = await _flag_source(settings)
    return ServerState(
        settings=settings,
        policy_source=policy_source,
        scope_source=scope_source,
        faq_source=faq_source,
        flag_source=flag_source,
        claude_clients=(single_client, agent_client),
        planners=planners,
        # Opens its channel lazily: a single-strategy deployment never connects to ms-retriever.
        knowledge_probe=GrpcKnowledgeProbe(
            settings.RETRIEVER_TARGET,
            timeout=settings.PROBE_TIMEOUT_SECONDS,
            top_n=settings.PROBE_TOP_N,
            max_message_bytes=settings.GRPC_MAX_MESSAGE_BYTES,
        ),
    )


async def _flag_source(settings: Settings) -> RefreshingSource[FeatureFlags] | None:
    """The feature flags, when FEATURE_FLAGS_SOURCE is appconfig. Unlike the policy, they may fail at startup."""
    if settings.FEATURE_FLAGS_SOURCE != "appconfig":
        return None
    source = RefreshingSource(
        _loader(settings, source="appconfig", path="", profile=settings.FEATURE_FLAGS_PROFILE),
        parse_feature_flags,
        name="feature flags",
        refresh_seconds=settings.CONFIG_REFRESH_SECONDS,
    )
    try:
        await source.current()
    except ApplicationError:
        logger.warning(
            "Feature flags not loaded; planning with PLANNER_STRATEGY=%s until they load",
            settings.PLANNER_STRATEGY,
            exc_info=True,
        )
    return source


def _single_planner(settings: Settings) -> tuple[AsyncAnthropicBedrockMantle, ClaudePlanner]:
    client = AsyncAnthropicBedrockMantle(
        aws_region=settings.AWS_REGION,
        max_retries=settings.PLANNER_MAX_RETRIES,
        timeout=settings.PLANNER_TIMEOUT_SECONDS,
    )
    planner = ClaudePlanner(
        client,
        model_id=settings.PLANNER_MODEL_ID,
        effort=settings.PLANNER_EFFORT,
        thinking_display=settings.PLANNER_THINKING_DISPLAY,
        max_tokens=settings.PLANNER_MAX_TOKENS,
    )
    return client, planner


def _agent_planner(settings: Settings) -> tuple[AsyncAnthropicBedrockMantle, ClaudeAgentPlanner]:
    fallbacks: list[BetaFallbackParam] = (
        [{"model": settings.AGENT_FALLBACK_MODEL_ID}] if settings.AGENT_FALLBACK_MODEL_ID else []
    )
    client = AsyncAnthropicBedrockMantle(
        aws_region=settings.AWS_REGION,
        max_retries=settings.PLANNER_MAX_RETRIES,
        timeout=settings.AGENT_CALL_TIMEOUT_SECONDS,
        # Retries a refused call on the fallback model (beta). An empty chain turns it off.
        middleware=[BetaRefusalFallbackMiddleware(fallbacks)],
    )
    agent = ClaudeAgentPlanner(
        client,
        model_id=settings.AGENT_MODEL_ID,
        effort=settings.AGENT_EFFORT,
        thinking_display=settings.PLANNER_THINKING_DISPLAY,
        max_tokens=settings.AGENT_MAX_TOKENS,
        max_model_calls=settings.AGENT_MAX_MODEL_CALLS,
        deadline_seconds=settings.AGENT_DEADLINE_SECONDS,
        submit_reserve_seconds=settings.AGENT_SUBMIT_RESERVE_SECONDS,
    )
    return client, agent


async def close_state(state: ServerState) -> None:
    for client in state.claude_clients:
        await client.close()
    await state.knowledge_probe.close()


def get_plan_turn_use_case(state: ServerState) -> PlanTurnUseCase:
    return PlanTurnUseCase(
        planners=state.planners,
        policy_source=state.policy_source,
        scope_source=state.scope_source,
        faq_source=state.faq_source,
        default_strategy=PlannerStrategy(state.settings.PLANNER_STRATEGY),
        flag_source=state.flag_source,
        max_questions=state.settings.MAX_QUESTIONS,
        history_turns=state.settings.HISTORY_TURNS,
        knowledge_probe=state.knowledge_probe,
        max_lookups=state.settings.PROBE_MAX_CALLS,
    )
