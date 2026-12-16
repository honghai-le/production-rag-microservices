from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette import status

from src.applications.errors import (
    ApplicationError,
    AuthenticationError,
    DependencyUnavailableError,
    InvalidInputError,
    ModelProviderError,
    NotFoundError,
    ProviderConfigurationError,
)

logger = logging.getLogger(__name__)


def _request_id_from(request: Request) -> str:
    return getattr(request.state, "request_id", "")


def _error_payload(request: Request, *, code: str, message: str, detail: Any = None) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "detail": detail,
            "path": str(request.url.path),
            "request_id": _request_id_from(request),
        }
    }


def _status_code_for(exc: ApplicationError) -> int:
    if isinstance(exc, InvalidInputError):
        return status.HTTP_400_BAD_REQUEST
    if isinstance(exc, AuthenticationError):
        return status.HTTP_401_UNAUTHORIZED
    if isinstance(exc, NotFoundError):
        return status.HTTP_404_NOT_FOUND
    if isinstance(exc, DependencyUnavailableError):
        return status.HTTP_503_SERVICE_UNAVAILABLE
    if isinstance(exc, ModelProviderError):
        return status.HTTP_502_BAD_GATEWAY
    if isinstance(exc, ProviderConfigurationError):
        return status.HTTP_500_INTERNAL_SERVER_ERROR
    return status.HTTP_500_INTERNAL_SERVER_ERROR


def register_exception_handlers(app: FastAPI) -> None:
    """Errors raised before a stream starts. Once an SSE stream has started, errors are `error` events."""

    @app.exception_handler(ApplicationError)
    async def application_error_handler(request: Request, exc: ApplicationError) -> JSONResponse:
        status_code = _status_code_for(exc)
        log_method = logger.warning if status_code < 500 else logger.error
        log_method("Application error: code=%s path=%s", exc.code, request.url.path, exc_info=status_code >= 500)
        headers = {"WWW-Authenticate": "Bearer"} if status_code == status.HTTP_401_UNAUTHORIZED else None
        return JSONResponse(
            status_code=status_code,
            content=_error_payload(
                request,
                code=exc.code,
                message=exc.message,
                detail=exc.detail,
            ),
            headers=headers,
        )

    @app.exception_handler(RequestValidationError)
    async def request_validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_error_payload(
                request,
                code="request_validation_error",
                message="Request validation failed.",
                detail=exc.errors(),
            ),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled exception for path=%s", request.url.path, exc_info=True)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                request,
                code="internal_server_error",
                message="Internal server error.",
            ),
        )
