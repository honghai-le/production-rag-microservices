"""Step 9: the version waits for review. Serving never reads staging chunks."""

from __future__ import annotations

from src.applications.dtos import StatusResponse, VersionContext
from src.applications.errors import ApplicationError, IngestionError
from src.applications.ports import DocumentStorePort, EventPublisherPort
from src.applications.use_cases.status_change import change_status
from src.domains import DocumentStatus


class MarkStagingUseCase:
    def __init__(self, store: DocumentStorePort, events: EventPublisherPort) -> None:
        self._store = store
        self._events = events

    def execute(self, context: VersionContext) -> StatusResponse:
        try:
            change_status(self._store, context.document_id, context.version, DocumentStatus.STAGING)
            self._events.publish("document.staging", {"document_id": context.document_id, "version": context.version})
        except ApplicationError:
            raise
        except Exception as exc:
            raise IngestionError("The version could not be marked staging.", cause=exc) from exc
        return StatusResponse(status=DocumentStatus.STAGING)
