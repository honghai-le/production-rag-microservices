from __future__ import annotations

from src.applications.use_cases import (
    ApproveVersionUseCase,
    DeleteDocumentUseCase,
    GetDocumentUseCase,
    RejectVersionUseCase,
)
from src.presenters.clients import get_document_store, get_event_publisher, get_index_writer


def get_get_document_use_case() -> GetDocumentUseCase:
    return GetDocumentUseCase(get_document_store())


def get_approve_version_use_case() -> ApproveVersionUseCase:
    return ApproveVersionUseCase(get_document_store(), get_index_writer(), get_event_publisher())


def get_reject_version_use_case() -> RejectVersionUseCase:
    return RejectVersionUseCase(get_document_store(), get_index_writer())


def get_delete_document_use_case() -> DeleteDocumentUseCase:
    return DeleteDocumentUseCase(get_document_store(), get_index_writer(), get_event_publisher())
