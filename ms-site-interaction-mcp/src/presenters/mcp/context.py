"""Who is calling and which singletons serve the call: read from the request, never from tool arguments."""

from __future__ import annotations

from fastmcp import Context
from fastmcp.exceptions import ToolError
from fastmcp.server.dependencies import get_access_token

from src.configs.settings import Settings
from src.domains import Caller
from src.presenters.mcp.dependencies import ServerState

LOCAL_CALLER = Caller(user_id="local-developer", tenant="local")


def server_state(ctx: Context) -> ServerState:
    state: ServerState = ctx.lifespan_context["state"]
    return state


def current_caller(settings: Settings) -> Caller:
    """The signed-in user from the verified access token (the verifier already checked it and its scopes)."""
    if settings.MCP_AUTH_MODE == "none":
        return LOCAL_CALLER
    token = get_access_token()
    claims = token.claims if token else {}
    user_id, tenant = claims.get("sub"), claims.get(settings.MCP_TENANT_CLAIM)
    if not user_id or not tenant:
        raise ToolError("The access token does not name a user and a tenant. Sign in again.")
    return Caller(user_id=str(user_id), tenant=str(tenant))
