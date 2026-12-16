from __future__ import annotations

from dataclasses import dataclass

from src.domains import DocumentVersion


@dataclass(frozen=True)
class GetDocumentRequest:
    document_id: str
    tenant: str


@dataclass(frozen=True)
class DocumentView:
    document_id: str
    versions: tuple[DocumentVersion, ...]


@dataclass(frozen=True)
class ReviewRequest:
    document_id: str
    version: str
    tenant: str
    reviewer: str
    reason: str = ""


@dataclass(frozen=True)
class DeleteDocumentRequest:
    document_id: str
    tenant: str
    requested_by: str
