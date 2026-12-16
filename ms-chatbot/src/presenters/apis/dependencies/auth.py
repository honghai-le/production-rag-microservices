from __future__ import annotations

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.applications.errors import AuthenticationError
from src.domains import UserContext

bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> UserContext:
    """Every route but /health depends on this. Raises AuthenticationError (401)."""
    if credentials is None:
        raise AuthenticationError("Missing bearer token.")
    user: UserContext = await request.app.state.token_verifier.verify(credentials.credentials)
    return user
