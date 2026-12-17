from __future__ import annotations

import asyncio
import contextlib
from dataclasses import dataclass, field

from anthropic.lib.bedrock import AsyncAnthropicBedrockMantle

from src.applications.errors import ConfigUnavailableError
from src.applications.use_cases import RouteQueriesUseCase
from src.configs.settings import Settings
from src.domains import Policy, Scope
from src.domains.prompts import build_system_prompt
from src.infrastructures.configs import (
    AppConfigDocumentLoader,
    DocumentLoader,
    FileDocumentLoader,
    RefreshingSource,
    parse_policy,
    parse_scope,
)
from src.infrastructures.llms import ClaudeReasoner


@dataclass
class ServerState:
    """Singletons built once at startup; the gRPC counterpart of FastAPI's app.state."""

    settings: Settings
    policy_source: RefreshingSource[Policy]
    scope_source: RefreshingSource[Scope]
    claude_client: AsyncAnthropicBedrockMantle
    reasoner: ClaudeReasoner
    background_tasks: set[asyncio.Task[None]] = field(default_factory=set)  # audits in flight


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
    # Load both and render the reasoning prompt at startup, so a broken file fails the deployment.
    scope = await scope_source.current()
    if await policy_source.current() is None or scope is None:
        raise ConfigUnavailableError("The routing policy and the scope must load at startup.")
    build_system_prompt(scope)

    claude_client = AsyncAnthropicBedrockMantle(
        aws_region=settings.AWS_REGION,
        max_retries=settings.ROUTER_MAX_RETRIES,
        timeout=settings.ROUTER_TIMEOUT_SECONDS,
    )
    reasoner = ClaudeReasoner(
        claude_client,
        model_id=settings.ROUTER_MODEL_ID,
        effort=settings.ROUTER_EFFORT,
        thinking_display=settings.ROUTER_THINKING_DISPLAY,
        max_tokens=settings.ROUTER_MAX_TOKENS,
    )
    return ServerState(
        settings=settings,
        policy_source=policy_source,
        scope_source=scope_source,
        claude_client=claude_client,
        reasoner=reasoner,
    )


async def close_state(state: ServerState) -> None:
    # Give audits in flight a moment; they only write logs.
    if state.background_tasks:
        with contextlib.suppress(TimeoutError):
            await asyncio.wait_for(asyncio.gather(*state.background_tasks, return_exceptions=True), timeout=5)
    await state.claude_client.close()


def get_route_queries_use_case(state: ServerState) -> RouteQueriesUseCase:
    return RouteQueriesUseCase(
        policy_source=state.policy_source,
        scope_source=state.scope_source,
        reasoner=state.reasoner,
        history_turns=state.settings.HISTORY_TURNS,
        audit_sample_rate=state.settings.AUDIT_SAMPLE_RATE,
        background_tasks=state.background_tasks,
    )
