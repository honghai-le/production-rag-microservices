"""Review: a staging version goes live; the version live before it is superseded."""

from __future__ import annotations

from src.applications.dtos import ReviewRequest
from src.applications.errors import ApplicationError, IngestionError
from src.applications.ports import DocumentStorePort, EventPublisherPort, IndexWriterPort
from src.applications.use_cases.status_change import change_status, ensure_transition, visible_version
from src.domains import DocumentStatus


class ApproveVersionUseCase:
    def __init__(self, store: DocumentStorePort, index: IndexWriterPort, events: EventPublisherPort) -> None:
        self._store = store
        self._index = index
        self._events = events

    def execute(self, request: ReviewRequest) -> None:
        # TODO: four eyes: the reviewer must not be the uploader.
        document_id, version = request.document_id, request.version
        try:
            ensure_transition(
                visible_version(self._store, document_id, version, tenant=request.tenant), DocumentStatus.LIVE
            )
            previous = self._store.live_version(document_id)
            # Order matters: the new version is searchable before the old one disappears, so there is no gap.
            self._index.set_status(document_id, version, DocumentStatus.LIVE.value)
            change_status(self._store, document_id, version, DocumentStatus.LIVE)
            if previous is not None and previous.version != version:
                self._index.set_status(document_id, previous.version, DocumentStatus.SUPERSEDED.value)
                change_status(self._store, document_id, previous.version, DocumentStatus.SUPERSEDED)
                self._events.publish("document.superseded", {"document_id": document_id, "version": previous.version})
            self._events.publish(
                "document.live", {"document_id": document_id, "version": version, "reviewer": request.reviewer}
            )
        except ApplicationError:
            raise
        except Exception as exc:
            raise IngestionError("The version could not be approved.", cause=exc) from exc
