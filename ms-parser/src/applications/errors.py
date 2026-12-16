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


class UnsupportedFileTypeError(InvalidInputError):
    """No parser for this file. Retrying cannot help."""

    code = "unsupported_file_type"


class FileTooLargeError(InvalidInputError):
    """Over MAX_FILE_MB. Retrying cannot help."""

    code = "file_too_large"


class CorruptFileError(InvalidInputError):
    """The library could not open the file (damaged, or password protected)."""

    code = "corrupt_file"


class ConversionError(ApplicationError):
    """LibreOffice failed or timed out on a legacy .doc file."""

    code = "conversion_failed"


class ParseFailedError(ApplicationError):
    """Anything unexpected while parsing a file."""

    code = "parse_failed"
