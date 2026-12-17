"""MCP presenter: streamable HTTP, stateless, OAuth-protected. Run it with
uvicorn src.presenters.mcp.app:create_app --factory --host 0.0.0.0 --port 8080
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from mcp.server import MCPServer
from mcp.server.auth.settings import AuthSettings
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import AnyHttpUrl
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route

from src.applications.errors import ProviderConfigurationError
from src.configs.settings import Settings, get_settings
from src.infrastructures.auth import JwtTokenVerifier
from src.presenters.dependencies import ServerState, build_state, close_state
from src.presenters.mcp.tools import register_tools

INSTRUCTIONS = (
    "Search the organization's knowledge base and read its approved FAQ answers. Every result is "
    "limited to what the signed-in user may read."
)


def _check(settings: Settings) -> None:
    missing = [
        name
        for name in ("MCP_RESOURCE_URL", "MCP_ISSUER_URL", "MCP_JWKS_URL", "MCP_AUDIENCE")
        if not getattr(settings, name)
    ]
    if missing or not settings.MCP_ALLOWED_HOSTS:
        raise ProviderConfigurationError(
            "The MCP presenter needs its OAuth settings and MCP_ALLOWED_HOSTS.", detail={"missing": missing}
        )


def create_app() -> Starlette:
    settings = get_settings()
    logging.basicConfig(level=settings.LOG_LEVEL.upper())
    _check(settings)

    mcp = MCPServer(
        settings.APP_NAME,
        instructions=INSTRUCTIONS,
        token_verifier=JwtTokenVerifier(
            jwks_url=settings.MCP_JWKS_URL, issuer=settings.MCP_ISSUER_URL, audience=settings.MCP_AUDIENCE
        ),
        auth=AuthSettings(
            issuer_url=AnyHttpUrl(settings.MCP_ISSUER_URL),
            resource_server_url=AnyHttpUrl(settings.MCP_RESOURCE_URL),
            required_scopes=settings.MCP_REQUIRED_SCOPES,
        ),
    )
    holder: dict[str, ServerState] = {}
    register_tools(mcp, lambda: holder["state"])

    # Stateless with JSON responses: any task behind the load balancer can serve any request.
    # The Host check stops DNS rebinding; behind a load balancer it must list the real host names.
    mcp_app = mcp.streamable_http_app(
        stateless_http=True,
        json_response=True,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=settings.MCP_ALLOWED_HOSTS,
            allowed_origins=settings.MCP_ALLOWED_ORIGINS,
        ),
    )

    @asynccontextmanager
    async def lifespan(app: Starlette) -> AsyncIterator[None]:
        holder["state"] = await build_state(settings)
        # A mounted app's own lifespan does not run: the host enters the session manager.
        async with mcp.session_manager.run():
            try:
                yield
            finally:
                await close_state(holder["state"])

    async def health(request: Request) -> JSONResponse:
        return JSONResponse({"status": "ok"})

    # /health for the load balancer (no token); /mcp and the OAuth metadata routes from the SDK.
    return Starlette(routes=[Route("/health", health), Mount("/", app=mcp_app)], lifespan=lifespan)
