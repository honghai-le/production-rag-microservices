"""Errors leave a Lambda as exceptions. Step Functions retries or catches them by class name
(the errorType), so the class names in src/applications/errors.py are part of the contract."""

from __future__ import annotations

import functools
import logging
from collections.abc import Callable
from typing import Any, TypeVar

from pydantic import BaseModel, ValidationError

from src.applications.errors import ApplicationError, InvalidInputError

logger = logging.getLogger(__name__)

LambdaEvent = dict[str, Any]
LambdaHandler = Callable[[LambdaEvent, Any], dict[str, Any]]
BodyT = TypeVar("BodyT", bound=BaseModel)


def parse_event(model: type[BodyT], event: LambdaEvent) -> BodyT:
    """The event as a pydantic body. A bad event is the caller's bug: InvalidInputError, never retried."""
    try:
        return model.model_validate(event)
    except ValidationError as exc:
        raise InvalidInputError("Event validation failed.", detail=exc.errors(), cause=exc) from exc


def log_errors(handler: LambdaHandler) -> LambdaHandler:
    """Log once with the error code and the Lambda request id, then re-raise for Step Functions."""

    @functools.wraps(handler)
    def wrapper(event: LambdaEvent, context: Any) -> dict[str, Any]:
        request_id = getattr(context, "aws_request_id", "")
        try:
            return handler(event, context)
        except InvalidInputError as exc:
            logger.warning("Invalid input: code=%s request_id=%s", exc.code, request_id)
            raise
        except ApplicationError as exc:
            logger.error("Application error: code=%s request_id=%s", exc.code, request_id, exc_info=True)
            raise
        except Exception:
            logger.exception("Unhandled exception: request_id=%s", request_id)
            raise

    return wrapper
