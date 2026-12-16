"""What the state machine passes between steps: locations and counts, never document content."""

from __future__ import annotations

from dataclasses import dataclass

from src.domains import ArtifactPaths, DocumentMetadata, DocumentStatus, ObjectLocation, Reader


@dataclass(frozen=True)
class WorkflowStart:
    """The execution input, written by HandleScanResult."""

    upload_id: str
    document_id: str
    version: str
    filename: str


@dataclass(frozen=True)
class VersionContext:
    """RegisterVersion's output: the state every later step reads."""

    upload_id: str
    document_id: str
    version: str
    filename: str
    duplicate: bool
    reader: Reader
    metadata: DocumentMetadata
    raw_bucket: str
    derived_bucket: str
    paths: ArtifactPaths

    def derived(self, key: str) -> ObjectLocation:
        return ObjectLocation(bucket=self.derived_bucket, key=key)


@dataclass(frozen=True)
class NormalizeRequest:
    context: VersionContext
    parsed: bool  # the Parse state ran
    ocr: bool  # an OCR state ran


@dataclass(frozen=True)
class NormalizeResponse:
    canonical: ObjectLocation
    blocks: int


@dataclass(frozen=True)
class CheckContentResponse:
    allowed: bool
    pii_types: tuple[str, ...]  # allowed personal data found, for the review screen


@dataclass(frozen=True)
class IndexChunksResponse:
    indexed: int


@dataclass(frozen=True)
class StatusResponse:
    status: DocumentStatus


@dataclass(frozen=True)
class MarkFailedRequest:
    document_id: str
    version: str
    error_type: str | None  # the failed step's error class name, as Step Functions passes it
    cause: str | None
