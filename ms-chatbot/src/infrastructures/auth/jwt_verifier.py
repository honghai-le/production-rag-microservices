"""Bearer token check. The user, tenant and groups used for access filters come only from here."""

from __future__ import annotations

import asyncio

import jwt

from src.applications.errors import AuthenticationError
from src.domains import UserContext


class JwtVerifier:
    def __init__(self, *, jwks_url: str, issuer: str, audience: str) -> None:
        # Keeps the signing keys in memory; fetches the JWKS again only for an unknown key id.
        self._jwks = jwt.PyJWKClient(jwks_url, cache_keys=True)
        self._issuer = issuer
        self._audience = audience

    async def verify(self, token: str) -> UserContext:
        try:
            # May fetch the JWKS over HTTP, which blocks: run it in a worker thread.
            signing_key = await asyncio.to_thread(self._jwks.get_signing_key_from_jwt, token)
            claims = jwt.decode(
                token,
                signing_key.key,
                algorithms=["RS256"],
                audience=self._audience,
                issuer=self._issuer,
                options={"require": ["exp", "iss", "aud", "sub", "tenant"]},
            )
        except jwt.PyJWTError as exc:
            raise AuthenticationError("Invalid bearer token.", cause=exc) from exc
        # TODO: map the identity provider's claim names (tenant, groups, roles).
        return UserContext(
            user_id=str(claims["sub"]),
            tenant=str(claims["tenant"]),
            groups=tuple(claims.get("groups", [])),
            roles=tuple(claims.get("roles", [])),
        )
