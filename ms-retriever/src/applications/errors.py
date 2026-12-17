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


class ConfigUnavailableError(DependencyUnavailableError):
    """The FAQ has never loaded."""

    code = "config_unavailable"


class InvalidConfigError(ProviderConfigurationError):
    """The FAQ document is invalid. The last good version stays in use."""

    code = "invalid_config"


class FaqNotFoundError(NotFoundError):
    """No such entry, or expired, or not for this user. One error for all three, so a caller cannot
    learn which entries exist for other audiences."""

    code = "faq_not_found"
