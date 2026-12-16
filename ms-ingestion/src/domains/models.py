"""Entities of the ingestion service. No third-party imports."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class DocumentStatus(StrEnum):
    RECEIVED = "received"  # upload URL issued
    SCANNING = "scanning"  # file landed, malware scan running
    PROCESSING = "processing"  # workflow running
    STAGING = "staging"  # indexed, waiting for review; serving never reads it
    LIVE = "live"
    SUPERSEDED = "superseded"  # a newer version went live
    REJECTED = "rejected"  # malware, failed content check, or review said no
    FAILED = "failed"  # workflow error; can be retried
    DELETED = "deleted"


class Reader(StrEnum):
    """Which service reads the file first."""

    PARSER = "parser"  # digital-native files; pages it cannot read go to OCR afterwards
    OCR = "ocr"  # images: the whole file


@dataclass(frozen=True)
class ObjectLocation:
    bucket: str
    key: str


@dataclass(frozen=True)
class Caller:
    """Who calls the API, from the claims API Gateway's JWT authorizer verified."""

    user_id: str
    tenant: str
    roles: tuple[str, ...]


@dataclass(frozen=True)
class DocumentMetadata:
    title: str
    tenant: str
    access_groups: tuple[str, ...]
    owner: str
    language: str | None = None
    valid_from: str | None = None  # ISO 8601
    valid_to: str | None = None


@dataclass(frozen=True)
class Upload:
    upload_id: str
    document_id: str
    filename: str
    metadata: DocumentMetadata
    uploaded_by: str


@dataclass(frozen=True)
class DocumentVersion:
    document_id: str
    version: str  # sha256 of the file bytes
    filename: str
    status: DocumentStatus
    metadata: DocumentMetadata
    failure_reason: str | None = None
