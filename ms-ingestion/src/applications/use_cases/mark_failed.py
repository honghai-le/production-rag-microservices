"""The state machine's catch-all. ContentRejectedError means rejected; any other error, failed (retryable)."""

from __future__ import annotations

import logging

from src.applications.dtos import MarkFailedRequest, StatusResponse
from src.applications.errors import ApplicationError, ContentRejectedError, IngestionError, NotFoundError
from src.applications.ports import DocumentStorePort, EventPublisherPort
from src.applications.use_cases.status_change import change_status
from src.domains import DocumentStatus

logger = logging.getLogger(__name__)


class MarkFailedUseCase:
    def __init__(self, store: DocumentStorePort, events: EventPublisherPort) -> None:
        self._store = store
        self._events = events

    def execute(self, request: MarkFailedRequest) -> StatusResponse:
        # Step Functions gives the error's class name, so the name is the contract.
        rejected = request.error_type == ContentRejectedError.__name__
        status = DocumentStatus.REJECTED if rejected else DocumentStatus.FAILED
        try:
            change_status(self._store, request.document_id, request.version, status, reason=request.cause)
            self._events.publish(
                "document.failed",
                {"document_id": request.document_id, "version": request.version, "status": status.value},
            )
        except NotFoundError:
            # RegisterVersion failed before the record existed. The failed-executions alarm covers it.
            logger.warning("No version record to mark: document_id=%s", request.document_id)
        except ApplicationError:
            raise
        except Exception as exc:
            raise IngestionError("The version could not be marked failed.", cause=exc) from exc
        return StatusResponse(status=status)
