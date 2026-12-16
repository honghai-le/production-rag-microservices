"""Review: a staging version is rejected and its chunks leave the index."""

from __future__ import annotations

from src.applications.dtos import ReviewRequest
from src.applications.errors import ApplicationError, IngestionError
from src.applications.ports import DocumentStorePort, IndexWriterPort
from src.applications.use_cases.status_change import change_status, ensure_transition, visible_version
from src.domains import DocumentStatus


class RejectVersionUseCase:
    def __init__(self, store: DocumentStorePort, index: IndexWriterPort) -> None:
        self._store = store
        self._index = index

    def execute(self, request: ReviewRequest) -> None:
        document_id, version = request.document_id, request.version
        try:
            ensure_transition(
                visible_version(self._store, document_id, version, tenant=request.tenant), DocumentStatus.REJECTED
            )
            self._index.delete_version(document_id, version)
            change_status(self._store, document_id, version, DocumentStatus.REJECTED, reason=request.reason)
        except ApplicationError:
            raise
        except Exception as exc:
            raise IngestionError("The version could not be rejected.", cause=exc) from exc
