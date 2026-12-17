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
    """No routing policy or scope has been loaded yet. Nothing is routed: ms-chatbot hands off."""

    code = "config_unavailable"


class InvalidConfigError(ProviderConfigurationError):
    """The policy or scope document is invalid. The last good version stays in use."""

    code = "invalid_config"


class ReasonerError(ModelProviderError):
    """The reasoning tier failed, declined, timed out or did not call its tool. The rules decide instead."""

    code = "reasoner_error"
