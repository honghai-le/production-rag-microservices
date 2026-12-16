"""The token is verified before the request reaches this code: API Gateway's JWT authorizer checks the
signature, issuer, audience and expiry, and passes the claims on. Mangum keeps the raw event in the ASGI scope."""

from __future__ import annotations

from typing import Any

from fastapi import Depends, Request

from src.applications.errors import AuthenticationError, PermissionDeniedError
from src.configs.settings import Settings
from src.domains import Caller
from src.presenters.apis.dependencies.common import get_settings


def get_caller(request: Request, settings: Settings = Depends(get_settings)) -> Caller:
    event: dict[str, Any] = request.scope.get("aws.event") or {}
    claims = event.get("requestContext", {}).get("authorizer", {}).get("jwt", {}).get("claims")
    if not claims:
        # Run locally (server.py) there is no authorizer in front. TODO: verify the token here for local runs.
        raise AuthenticationError("No verified token.")
    tenant = claims.get(settings.TENANT_CLAIM)
    if not tenant:
        raise PermissionDeniedError("The token carries no tenant.")
    return Caller(user_id=claims["sub"], tenant=str(tenant), roles=_claim_list(claims.get(settings.ROLES_CLAIM)))


def require_uploader(caller: Caller = Depends(get_caller), settings: Settings = Depends(get_settings)) -> Caller:
    return _require(caller, settings.UPLOADER_ROLE)


def require_reviewer(caller: Caller = Depends(get_caller), settings: Settings = Depends(get_settings)) -> Caller:
    return _require(caller, settings.REVIEWER_ROLE)


def require_member(caller: Caller = Depends(get_caller), settings: Settings = Depends(get_settings)) -> Caller:
    """Uploaders and reviewers may read document status."""
    if not {settings.UPLOADER_ROLE, settings.REVIEWER_ROLE} & set(caller.roles):
        raise PermissionDeniedError("Not allowed.")
    return caller


def _require(caller: Caller, role: str) -> Caller:
    if role not in caller.roles:
        raise PermissionDeniedError("Not allowed.", detail={"required_role": role})
    return caller


def _claim_list(value: Any) -> tuple[str, ...]:
    """An HTTP API passes an array claim as one string, "[a b]"."""
    if isinstance(value, list):
        return tuple(str(item) for item in value)
    if isinstance(value, str):
        return tuple(value.strip("[]").split())
    return ()
