"""Step 1: the version record, the duplicate check, the reader, and the S3 paths every later step uses."""

from __future__ import annotations

from src.applications.dtos import VersionContext, WorkflowStart
from src.applications.errors import ApplicationError, IngestionError
from src.applications.ports import DocumentStorePort
from src.domains import ArtifactPaths, DocumentStatus, DocumentVersion, reader_for


class RegisterVersionUseCase:
    def __init__(self, store: DocumentStorePort, *, raw_bucket: str, derived_bucket: str) -> None:
        self._store = store
        self._raw_bucket = raw_bucket
        self._derived_bucket = derived_bucket

    def execute(self, start: WorkflowStart) -> VersionContext:
        try:
            upload = self._store.get_upload(start.upload_id)
            existing = self._store.find_by_hash(upload.metadata.tenant, start.version)
            # The same content under another document of this tenant. (A retry of this step finds its own record.)
            duplicate = existing is not None and existing.document_id != start.document_id
            if not duplicate:
                self._store.create_version(
                    DocumentVersion(
                        document_id=start.document_id,
                        version=start.version,
                        filename=start.filename,
                        status=DocumentStatus.PROCESSING,
                        metadata=upload.metadata,
                    )
                )
        except ApplicationError:
            raise
        except Exception as exc:
            raise IngestionError("The version could not be registered.", cause=exc) from exc
        return VersionContext(
            upload_id=start.upload_id,
            document_id=start.document_id,
            version=start.version,
            filename=start.filename,
            duplicate=duplicate,
            reader=reader_for(start.filename),
            metadata=upload.metadata,
            raw_bucket=self._raw_bucket,
            derived_bucket=self._derived_bucket,
            paths=ArtifactPaths.for_version(start.document_id, start.version, start.filename),
        )
