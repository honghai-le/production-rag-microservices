"""Before the workflow: record the upload and hand the browser a presigned POST to the landing bucket."""

from __future__ import annotations

import uuid

from src.applications.dtos import CreateUploadRequest, CreateUploadResponse
from src.applications.errors import ApplicationError, IngestionError, NotFoundError
from src.applications.ports import DocumentStorePort, ObjectStoragePort
from src.domains import ObjectLocation, Upload


class CreateUploadUseCase:
    def __init__(
        self,
        storage: ObjectStoragePort,
        store: DocumentStorePort,
        *,
        landing_bucket: str,
        max_bytes: int,
        url_ttl: int,
    ) -> None:
        self._storage = storage
        self._store = store
        self._landing_bucket = landing_bucket
        self._max_bytes = max_bytes
        self._url_ttl = url_ttl

    def execute(self, request: CreateUploadRequest) -> CreateUploadResponse:
        try:
            if request.document_id is not None:
                self._check_existing(request.document_id, tenant=request.metadata.tenant)
            upload_id = f"up_{uuid.uuid4().hex}"
            document_id = request.document_id or f"doc_{uuid.uuid4().hex}"
            self._store.create_upload(
                Upload(
                    upload_id=upload_id,
                    document_id=document_id,
                    filename=request.filename,
                    metadata=request.metadata,
                    uploaded_by=request.uploaded_by,
                )
            )
            presigned = self._storage.presigned_upload(
                ObjectLocation(bucket=self._landing_bucket, key=f"{upload_id}/{request.filename}"),
                max_bytes=self._max_bytes,
                expires_in=self._url_ttl,
            )
        except ApplicationError:
            raise
        except Exception as exc:
            raise IngestionError("The upload could not be created.", cause=exc) from exc
        return CreateUploadResponse(
            upload_id=upload_id,
            document_id=document_id,
            upload_url=presigned.url,
            upload_fields=presigned.fields,
            expires_in=self._url_ttl,
        )

    def _check_existing(self, document_id: str, *, tenant: str) -> None:
        """A new version must belong to a document of the caller's tenant."""
        versions = self._store.list_versions(document_id)
        if not any(v.metadata.tenant == tenant for v in versions):
            raise NotFoundError("Document not found.", detail={"document_id": document_id})
