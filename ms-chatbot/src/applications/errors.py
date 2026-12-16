from __future__ import annotations

from typing import Any


class ApplicationError(Exception):
    """Base application error that does not depend on any transport framework."""

    code = "application_error"

    def __init__(
        self,
        message: str,
        *,
        detail: Any = None,
        cause: BaseException | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail
        self.__cause__ = cause


class InvalidInputError(ApplicationError):
    code = "invalid_input"


class NotFoundError(ApplicationError):
    code = "not_found"


class ProviderConfigurationError(ApplicationError):
    code = "provider_configuration_error"


class ModelProviderError(ApplicationError):
    """A model call failed (Bedrock, Claude, Cohere). Safe to retry."""

    code = "model_provider_error"


class DependencyUnavailableError(ApplicationError):
    """Another service or a data store failed. Safe to retry."""

    code = "dependency_unavailable"


class AuthenticationError(ApplicationError):
    """Missing, expired or invalid bearer token."""

    code = "unauthenticated"


class GuardrailUnavailableError(DependencyUnavailableError):
    """ms-guardrail failed. Safety fails closed: the answer stops."""

    code = "safety_check_unavailable"


class AnswerRefusedError(ApplicationError):
    """The answer model declined (stop_reason "refusal"). The stream retracts what it sent."""

    code = "answer_refused"
