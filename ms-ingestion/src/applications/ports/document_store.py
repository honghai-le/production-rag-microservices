from __future__ import annotations

from typing import Protocol

from src.domains import DocumentStatus, DocumentVersion, Upload


class DocumentStorePort(Protocol):
    """Uploads and document versions. Every method raises DependencyUnavailableError when the store fails."""

    def create_upload(self, upload: Upload) -> None: ...

    def get_upload(self, upload_id: str) -> Upload:
        """Raise NotFoundError."""

    def create_version(self, version: DocumentVersion) -> None:
        """Idempotent: a retried step finds the record already there and changes nothing."""

    def get_version(self, document_id: str, version: str) -> DocumentVersion:
        """Raise NotFoundError."""

    def list_versions(self, document_id: str) -> list[DocumentVersion]: ...

    def live_version(self, document_id: str) -> DocumentVersion | None: ...

    def find_by_hash(self, tenant: str, version: str) -> DocumentVersion | None:
        """Same tenant and content hash, any status except rejected, failed or deleted."""

    def set_status(
        self,
        document_id: str,
        version: str,
        *,
        expected: DocumentStatus,
        target: DocumentStatus,
        reason: str | None = None,
    ) -> None:
        """Conditional on the expected status. Raise ConcurrentUpdateError if another writer changed it first."""
