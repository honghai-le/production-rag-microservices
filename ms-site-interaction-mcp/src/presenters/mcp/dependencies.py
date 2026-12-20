"""Singletons built once at startup and handed to the tools through the FastMCP lifespan."""

from __future__ import annotations

from dataclasses import dataclass

from playwright.async_api import Playwright, async_playwright

from src.applications.errors import ConfigUnavailableError, ProviderConfigurationError
from src.applications.ports import SessionStorePort
from src.applications.use_cases import (
    BrowserCalls,
    CloseBrowserUseCase,
    DevtoolsUseCase,
    InteractUseCase,
    NavigateUseCase,
    OpenBrowserUseCase,
    ReadPageUseCase,
)
from src.configs.settings import Settings
from src.domains import SessionLimits, SitePolicy
from src.infrastructures.browsers import AgentCoreBrowser, LocalBrowser
from src.infrastructures.configs import (
    AppConfigDocumentLoader,
    DocumentLoader,
    FileDocumentLoader,
    RefreshingSource,
    parse_site_policy,
)
from src.infrastructures.network import DnsResolver
from src.infrastructures.sessions import DynamoDbSessionStore, InMemorySessionStore


@dataclass
class ServerState:
    settings: Settings
    playwright: Playwright
    browser: AgentCoreBrowser | LocalBrowser
    policy_source: RefreshingSource[SitePolicy]
    open_browser: OpenBrowserUseCase
    close_browser: CloseBrowserUseCase
    read_page: ReadPageUseCase
    navigate: NavigateUseCase
    interact: InteractUseCase
    devtools: DevtoolsUseCase


def check_settings(settings: Settings) -> None:
    """Refuse combinations that would be unsafe or cannot work, before anything starts."""
    problems = []
    if settings.MCP_AUTH_MODE == "jwt":
        missing = [name for name in ("MCP_BASE_URL", "MCP_ISSUER_URL", "MCP_JWKS_URL", "MCP_AUDIENCE")
                   if not getattr(settings, name)]
        if missing:
            problems.append(f"missing {', '.join(missing)}")
        if not settings.MCP_ALLOWED_HOSTS:
            problems.append("MCP_ALLOWED_HOSTS is empty")
        if not settings.MCP_REQUEST_STATE_KEY:
            problems.append("MCP_REQUEST_STATE_KEY is empty (every task must seal approvals with the same key)")
    elif settings.BROWSER_BACKEND != "local" or settings.ENVIRONMENT == "production":
        problems.append("MCP_AUTH_MODE=none is only for local runs with BROWSER_BACKEND=local")
    if settings.BROWSER_BACKEND == "agentcore":
        if not settings.AGENTCORE_BROWSER_ID:
            problems.append("AGENTCORE_BROWSER_ID is empty")
        if settings.SESSION_STORE != "dynamodb" or not settings.SESSION_TABLE:
            problems.append("AgentCore sessions are shared between tasks: set SESSION_STORE=dynamodb and SESSION_TABLE")
    if any(len(key) < 32 for key in settings.request_state_keys):
        problems.append("request state keys need 32 bytes or more")
    if problems:
        raise ProviderConfigurationError(f"Invalid settings: {'; '.join(problems)}.")


def _policy_loader(settings: Settings) -> DocumentLoader:
    if settings.SITE_POLICY_SOURCE == "appconfig":
        return AppConfigDocumentLoader(
            application=settings.APPCONFIG_APPLICATION,
            environment=settings.APPCONFIG_ENVIRONMENT,
            profile=settings.SITE_POLICY_PROFILE,
            region=settings.AWS_REGION,
        )
    return FileDocumentLoader(settings.SITE_POLICY_FILE)


def _store(settings: Settings, limits: SessionLimits) -> SessionStorePort:
    if settings.SESSION_STORE == "dynamodb":
        return DynamoDbSessionStore(table_name=settings.SESSION_TABLE, region=settings.AWS_REGION, limits=limits)
    return InMemorySessionStore(limits=limits)


async def build_state(settings: Settings) -> ServerState:
    check_settings(settings)
    policy_source = RefreshingSource(
        _policy_loader(settings), parse_site_policy, name="site policy", refresh_seconds=settings.CONFIG_REFRESH_SECONDS
    )
    # Load it at startup, so a broken file fails the deployment instead of the first call.
    if await policy_source.current() is None:
        raise ConfigUnavailableError("The site policy must load at startup.")

    playwright = await async_playwright().start()
    driver_options = {
        "action_timeout_seconds": settings.ACTION_TIMEOUT_SECONDS,
        "navigation_timeout_seconds": settings.NAVIGATION_TIMEOUT_SECONDS,
        "max_events": settings.MAX_EVENTS,
    }
    browser: AgentCoreBrowser | LocalBrowser
    if settings.BROWSER_BACKEND == "agentcore":
        browser = AgentCoreBrowser(
            playwright,
            region=settings.AWS_REGION,
            browser_identifier=settings.AGENTCORE_BROWSER_ID,
            viewport=settings.viewport,
            connect_timeout_seconds=settings.CDP_CONNECT_TIMEOUT_SECONDS,
            **driver_options,
        )
    else:
        browser = LocalBrowser(
            playwright, headless=settings.LOCAL_HEADLESS, viewport=settings.viewport, **driver_options
        )

    limits = SessionLimits(
        idle_seconds=settings.SESSION_IDLE_SECONDS,
        max_seconds=settings.SESSION_MAX_SECONDS,
        per_user=settings.MAX_SESSIONS_PER_USER,
    )
    calls = BrowserCalls(
        browser=browser,
        store=_store(settings, limits),
        policy_source=policy_source,
        resolver=DnsResolver(timeout_seconds=settings.DNS_TIMEOUT_SECONDS),
        limits=limits,
        collect_devtools="devtools" in settings.ENABLED_TOOL_TAGS,
        max_events=settings.MAX_EVENTS,
    )
    return ServerState(
        settings=settings,
        playwright=playwright,
        browser=browser,
        policy_source=policy_source,
        open_browser=OpenBrowserUseCase(calls),
        close_browser=CloseBrowserUseCase(calls),
        read_page=ReadPageUseCase(
            calls,
            max_snapshot_chars=settings.MAX_SNAPSHOT_CHARS,
            max_refs=settings.MAX_REFS,
            max_text_chars=settings.MAX_TEXT_CHARS,
            max_find_results=settings.MAX_FIND_RESULTS,
        ),
        navigate=NavigateUseCase(calls),
        interact=InteractUseCase(calls, max_wait_seconds=settings.MAX_WAIT_SECONDS),
        devtools=DevtoolsUseCase(calls, max_text_chars=settings.MAX_TEXT_CHARS, upload_dir=settings.UPLOAD_DIR),
    )


async def close_state(state: ServerState) -> None:
    await state.browser.aclose()
    await state.playwright.stop()
