from __future__ import annotations

from dataclasses import dataclass

from src.applications.use_cases import RouteQueriesUseCase
from src.configs.settings import Settings
from src.infrastructures.policies import AppConfigPolicyLoader, PolicyLoader, RefreshingPolicySource, YamlPolicyLoader


@dataclass
class ServerState:
    """Singletons built once at startup; the gRPC counterpart of FastAPI's app.state."""

    settings: Settings
    policy_source: RefreshingPolicySource


async def build_state(settings: Settings) -> ServerState:
    loader: PolicyLoader
    if settings.POLICY_SOURCE == "appconfig":
        loader = AppConfigPolicyLoader(
            application=settings.APPCONFIG_APPLICATION,
            environment=settings.APPCONFIG_ENVIRONMENT,
            profile=settings.APPCONFIG_PROFILE,
            region=settings.AWS_REGION,
        )
    else:
        loader = YamlPolicyLoader(settings.POLICY_FILE)
    policy_source = RefreshingPolicySource(loader, refresh_seconds=settings.POLICY_REFRESH_SECONDS)
    await policy_source.current()  # load at startup, so a broken policy fails the deployment
    return ServerState(settings=settings, policy_source=policy_source)


async def close_state(state: ServerState) -> None:
    """Nothing to close: the AppConfig client has no open connection to release."""


def get_route_queries_use_case(state: ServerState) -> RouteQueriesUseCase:
    return RouteQueriesUseCase(policy_source=state.policy_source)
