from __future__ import annotations

from src.applications.dtos import DocumentView, GetDocumentRequest
from src.applications.errors import ApplicationError, IngestionError, NotFoundError
from src.applications.ports import DocumentStorePort


class GetDocumentUseCase:
    def __init__(self, store: DocumentStorePort) -> None:
        self._store = store

    def execute(self, request: GetDocumentRequest) -> DocumentView:
        try:
            versions = [
                v for v in self._store.list_versions(request.document_id) if v.metadata.tenant == request.tenant
            ]
        except ApplicationError:
            raise
        except Exception as exc:
            raise IngestionError("The document could not be read.", cause=exc) from exc
        if not versions:
            raise NotFoundError("Document not found.", detail={"document_id": request.document_id})
        return DocumentView(document_id=request.document_id, versions=tuple(versions))
