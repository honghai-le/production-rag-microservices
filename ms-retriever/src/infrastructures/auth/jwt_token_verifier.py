"""TokenVerifier of the MCP presenter: checks the caller's OAuth access token (a JWT).

The MCP SDK calls verify_token for every request and rejects the request when it returns None
or when a required scope is missing. The user and the access filters come from these claims
only, never from a tool argument.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Mapping
from typing import Any

import jwt
from mcp.server.auth.provider import AccessToken

from src.domains import UserContext

logger = logging.getLogger(__name__)


class JwtTokenVerifier:
    """Implements mcp.server.auth.provider.TokenVerifier."""

    def __init__(self, *, jwks_url: str, issuer: str, audience: str) -> None:
        # Keeps the signing keys in memory; fetches the JWKS again only for an unknown key id.
        self._jwks = jwt.PyJWKClient(jwks_url, cache_keys=True)
        self._issuer = issuer
        self._audience = audience

    async def verify_token(self, token: str) -> AccessToken | None:
        try:
            # May fetch the JWKS over HTTP, which blocks: run it in a worker thread.
            signing_key = await asyncio.to_thread(self._jwks.get_signing_key_from_jwt, token)
            claims: dict[str, Any] = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                audience=self._audience,
                issuer=self._issuer,
                options={"require": ["exp", "iss", "aud", "sub", "tenant"]},
            )
        except jwt.PyJWTError:
            logger.info("Rejected an MCP access token", exc_info=True)
            return None
        return AccessToken(
            token=token,
            # TODO: map the identity provider's claim names (client id, scope, tenant, groups, roles).
            client_id=str(claims.get("client_id") or claims.get("azp") or claims["sub"]),
            scopes=str(claims.get("scope", "")).split(),
            expires_at=int(claims["exp"]),
            resource=self._audience,
            subject=str(claims["sub"]),
            claims=claims,
        )


def user_from_claims(claims: Mapping[str, Any]) -> UserContext:
    return UserContext(
        user_id=str(claims["sub"]),
        tenant=str(claims["tenant"]),
        groups=tuple(str(g) for g in claims.get("groups", ())),
        roles=tuple(str(r) for r in claims.get("roles", ())),
    )
