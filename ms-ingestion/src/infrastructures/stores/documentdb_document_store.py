"""DocumentStorePort adapter: Amazon DocumentDB. Collections: uploads, versions."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any

from pymongo import ASCENDING, MongoClient
from pymongo.errors import PyMongoError

from src.applications.errors import ConcurrentUpdateError, DependencyUnavailableError, NotFoundError
from src.domains import DocumentMetadata, DocumentStatus, DocumentVersion, Upload

Document = dict[str, Any]

# Statuses that do not block a re-upload of the same content.
_NOT_DUPLICATES = [DocumentStatus.REJECTED.value, DocumentStatus.FAILED.value, DocumentStatus.DELETED.value]


@contextmanager
def _store_errors(operation: str) -> Iterator[None]:
    try:
        yield
    except PyMongoError as exc:
        raise DependencyUnavailableError(f"DocumentDB {operation} failed.", cause=exc) from exc


class DocumentDbDocumentStore:
    def __init__(self, client: MongoClient[Document], *, database: str) -> None:
        db = client[database]
        self._uploads = db["uploads"]
        self._versions = db["versions"]

    def ensure_indexes(self) -> None:
        with _store_errors("create_index"):
            self._versions.create_index([("document_id", ASCENDING), ("version", ASCENDING)], unique=True)
            self._versions.create_index([("metadata.tenant", ASCENDING), ("version", ASCENDING)])

    def create_upload(self, upload: Upload) -> None:
        with _store_errors("insert"):
            self._uploads.insert_one(
                {
                    "_id": upload.upload_id,
                    "document_id": upload.document_id,
                    "filename": upload.filename,
                    "metadata": asdict(upload.metadata),
                    "uploaded_by": upload.uploaded_by,
                    "created_at": datetime.now(UTC),
                }
            )

    def get_upload(self, upload_id: str) -> Upload:
        with _store_errors("find"):
            found = self._uploads.find_one({"_id": upload_id})
        if found is None:
            raise NotFoundError("Upload not found.", detail={"upload_id": upload_id})
        return Upload(
            upload_id=found["_id"],
            document_id=found["document_id"],
            filename=found["filename"],
            metadata=_metadata(found["metadata"]),
            uploaded_by=found["uploaded_by"],
        )

    def create_version(self, version: DocumentVersion) -> None:
        now = datetime.now(UTC)
        with _store_errors("upsert"):
            self._versions.update_one(
                {"document_id": version.document_id, "version": version.version},
                {
                    "$setOnInsert": {
                        "filename": version.filename,
                        "status": version.status.value,
                        "metadata": asdict(version.metadata),
                        "failure_reason": None,
                        "created_at": now,
                        "history": [{"status": version.status.value, "at": now, "reason": None}],
                    }
                },
                upsert=True,
            )

    def get_version(self, document_id: str, version: str) -> DocumentVersion:
        with _store_errors("find"):
            found = self._versions.find_one({"document_id": document_id, "version": version})
        if found is None:
            raise NotFoundError("Document version not found.", detail={"document_id": document_id, "version": version})
        return _version(found)

    def list_versions(self, document_id: str) -> list[DocumentVersion]:
        with _store_errors("find"):
            found = self._versions.find({"document_id": document_id}).sort("created_at", ASCENDING)
            return [_version(d) for d in found]

    def live_version(self, document_id: str) -> DocumentVersion | None:
        with _store_errors("find"):
            found = self._versions.find_one({"document_id": document_id, "status": DocumentStatus.LIVE.value})
        return _version(found) if found is not None else None

    def find_by_hash(self, tenant: str, version: str) -> DocumentVersion | None:
        with _store_errors("find"):
            found = self._versions.find_one(
                {"metadata.tenant": tenant, "version": version, "status": {"$nin": _NOT_DUPLICATES}}
            )
        return _version(found) if found is not None else None

    def set_status(
        self,
        document_id: str,
        version: str,
        *,
        expected: DocumentStatus,
        target: DocumentStatus,
        reason: str | None = None,
    ) -> None:
        now = datetime.now(UTC)
        with _store_errors("update"):
            # Conditional update: if another writer changed the status meanwhile, nothing is updated.
            result = self._versions.update_one(
                {"document_id": document_id, "version": version, "status": expected.value},
                {
                    "$set": {"status": target.value, "failure_reason": reason, "updated_at": now},
                    "$push": {"history": {"status": target.value, "at": now, "reason": reason}},
                },
            )
        if result.modified_count != 1:
            raise ConcurrentUpdateError(
                "The status changed meanwhile.", detail={"document_id": document_id, "version": version}
            )


def _metadata(raw: Document) -> DocumentMetadata:
    return DocumentMetadata(
        title=raw["title"],
        tenant=raw["tenant"],
        access_groups=tuple(raw["access_groups"]),
        owner=raw["owner"],
        language=raw.get("language"),
        valid_from=raw.get("valid_from"),
        valid_to=raw.get("valid_to"),
    )


def _version(raw: Document) -> DocumentVersion:
    return DocumentVersion(
        document_id=raw["document_id"],
        version=raw["version"],
        filename=raw["filename"],
        status=DocumentStatus(raw["status"]),
        metadata=_metadata(raw["metadata"]),
        failure_reason=raw.get("failure_reason"),
    )
