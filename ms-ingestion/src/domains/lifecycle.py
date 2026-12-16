"""Status changes a document version may make. Everything else is refused."""

from __future__ import annotations

from .models import DocumentStatus

ALLOWED_TRANSITIONS: dict[DocumentStatus, frozenset[DocumentStatus]] = {
    DocumentStatus.RECEIVED: frozenset({DocumentStatus.SCANNING}),
    DocumentStatus.SCANNING: frozenset({DocumentStatus.PROCESSING, DocumentStatus.REJECTED}),
    DocumentStatus.PROCESSING: frozenset({DocumentStatus.STAGING, DocumentStatus.REJECTED, DocumentStatus.FAILED}),
    DocumentStatus.FAILED: frozenset({DocumentStatus.PROCESSING}),
    DocumentStatus.STAGING: frozenset({DocumentStatus.LIVE, DocumentStatus.REJECTED}),
    DocumentStatus.LIVE: frozenset({DocumentStatus.SUPERSEDED, DocumentStatus.DELETED}),
    DocumentStatus.SUPERSEDED: frozenset({DocumentStatus.DELETED}),
    DocumentStatus.REJECTED: frozenset(),
    DocumentStatus.DELETED: frozenset(),
}


def can_transition(current: DocumentStatus, target: DocumentStatus) -> bool:
    return target in ALLOWED_TRANSITIONS[current]
