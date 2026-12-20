from __future__ import annotations

from typing import Any


class ApplicationError(Exception):
    """Base application error that does not depend on any transport framework.

    The message of every error here reaches the agent as a tool error (isError), so it says what to
    do next and never holds secrets, stack traces or page content.
    """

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


class DependencyUnavailableError(ApplicationError):
    """Another service or a data store failed. Safe to retry."""

    code = "dependency_unavailable"


class ConfigUnavailableError(DependencyUnavailableError):
    """No site policy has been loaded yet. Nothing is opened."""

    code = "config_unavailable"


class InvalidConfigError(ProviderConfigurationError):
    """The site policy is invalid. The last good version stays in use."""

    code = "invalid_config"


class SessionNotFoundError(NotFoundError):
    """Unknown, closed or expired browser handle, or a handle of another user (never said which)."""

    code = "session_not_found"


class SessionLimitError(ApplicationError):
    code = "session_limit"


class StaleRefError(InvalidInputError):
    """The ref is not in the last snapshot, or the element is gone from the page."""

    code = "stale_ref"


class SiteNotAllowedError(ApplicationError):
    """The URL, a redirect hop or the address it resolves to is not allowed by the site policy."""

    code = "site_not_allowed"


class ActionNotAllowedError(ApplicationError):
    """A read-only site, a protected field, or an action the policy refuses."""

    code = "action_not_allowed"


class BrowserError(DependencyUnavailableError):
    """The page or the browser failed or timed out."""

    code = "browser_error"
