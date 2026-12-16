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
    code = "authentication_failed"


class PermissionDeniedError(ApplicationError):
    code = "permission_denied"


class ConflictError(ApplicationError):
    code = "conflict"


class InvalidStatusChangeError(ConflictError):
    """The lifecycle does not allow this status change (for example approving a version not in staging)."""

    code = "invalid_status_change"


class ConcurrentUpdateError(ConflictError):
    """Another writer changed the status first."""

    code = "concurrent_update"


class ContentRejectedError(ApplicationError):
    """ms-guardrail found hidden instructions or disallowed personal data.

    The state machine catches it by class name and marks the version rejected: never retried.
    """

    code = "content_rejected"


class IngestionError(ApplicationError):
    """Anything unexpected. In a step, Step Functions does not retry it: the version is marked failed."""

    code = "ingestion_failed"
