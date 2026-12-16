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
    """Not an image or a PDF. Retrying cannot help."""

    code = "unsupported_file_type"


class DocumentTooLargeError(InvalidInputError):
    """More pages than MAX_PAGES. Retrying cannot help."""

    code = "document_too_large"


class VisionModelError(ModelProviderError):
    """Claude failed or declined a page and no fallback is set. Step Functions retries it."""

    code = "vision_model_error"


class OcrFailedError(ApplicationError):
    """Anything unexpected while reading a file."""

    code = "ocr_failed"
