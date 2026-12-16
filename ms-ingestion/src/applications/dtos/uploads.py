from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from src.domains import DocumentMetadata, ObjectLocation


@dataclass(frozen=True)
class CreateUploadRequest:
    filename: str
    metadata: DocumentMetadata
    uploaded_by: str
    document_id: str | None = None  # set for a new version of an existing document


@dataclass(frozen=True)
class CreateUploadResponse:
    upload_id: str
    document_id: str
    upload_url: str
    upload_fields: dict[str, str]  # form fields the browser posts with the file
    expires_in: int


@dataclass(frozen=True)
class ScanResultRequest:
    object: ObjectLocation
    scan_status: str  # NO_THREATS_FOUND, THREATS_FOUND, UNSUPPORTED, ACCESS_DENIED, FAILED


@dataclass(frozen=True)
class ScanResultResponse:
    action: Literal["started", "quarantined"]
    execution_arn: str | None = None
