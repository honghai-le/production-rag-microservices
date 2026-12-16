"""Every live or superseded version of a document leaves the index and is marked deleted."""

from __future__ import annotations

from src.applications.dtos import DeleteDocumentRequest
from src.applications.ports import DocumentStorePort, EventPublisherPort, IndexWriterPort


class DeleteDocumentUseCase:
    def __init__(self, store: DocumentStorePort, index: IndexWriterPort, events: EventPublisherPort) -> None:
        self._store = store
        self._index = index
        self._events = events

    def execute(self, request: DeleteDocumentRequest) -> None:
        # TODO: versions of the caller's tenant (NotFoundError if none); for each live or superseded one:
        # index.delete_version, change_status to deleted; then publish document.deleted.
        # Raw and derived files stay until the retention rule removes them.
        raise NotImplementedError
