"""ApplicationError -> gRPC status: the gRPC counterpart of an API's exception_handlers.py."""

from __future__ import annotations

import functools
import logging
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

import grpc

from src.applications.errors import (
    ApplicationError,
    DependencyUnavailableError,
    InvalidInputError,
    ModelProviderError,
    NotFoundError,
    ProviderConfigurationError,
)
from src.presenters.grpc.metadata import request_id_from

logger = logging.getLogger(__name__)

ServicerT = TypeVar("ServicerT")
RequestT = TypeVar("RequestT")
ResponseT = TypeVar("ResponseT")

ERROR_CODE_KEY = "error-code"
CLIENT_ERRORS = {grpc.StatusCode.INVALID_ARGUMENT, grpc.StatusCode.NOT_FOUND}


def status_code_for(exc: ApplicationError) -> grpc.StatusCode:
    if isinstance(exc, InvalidInputError):
        return grpc.StatusCode.INVALID_ARGUMENT
    if isinstance(exc, NotFoundError):
        return grpc.StatusCode.NOT_FOUND
    if isinstance(exc, ModelProviderError | DependencyUnavailableError):
        return grpc.StatusCode.UNAVAILABLE
    if isinstance(exc, ProviderConfigurationError):
        return grpc.StatusCode.FAILED_PRECONDITION
    return grpc.StatusCode.INTERNAL


def map_errors(
    handler: Callable[[ServicerT, RequestT, Any], Awaitable[ResponseT]],
) -> Callable[[ServicerT, RequestT, Any], Awaitable[ResponseT]]:
    """Wrap a servicer method: application errors become status codes, the rest becomes INTERNAL."""

    @functools.wraps(handler)
    async def wrapper(self: ServicerT, request: RequestT, context: Any) -> ResponseT:
        try:
            return await handler(self, request, context)
        except grpc.aio.AbortError:
            raise
        except ApplicationError as exc:
            code = status_code_for(exc)
            log_method = logger.warning if code in CLIENT_ERRORS else logger.error
            log_method(
                "Application error: code=%s method=%s request_id=%s",
                exc.code,
                handler.__name__,
                request_id_from(context),
                exc_info=code not in CLIENT_ERRORS,
            )
            await context.abort(code, exc.message, trailing_metadata=((ERROR_CODE_KEY, exc.code),))
        except Exception:
            logger.error("Unhandled exception method=%s request_id=%s", handler.__name__, request_id_from(context),
                         exc_info=True)
            await context.abort(grpc.StatusCode.INTERNAL, "Internal server error.")
        raise AssertionError("unreachable: context.abort always raises")

    return wrapper
