"""Use cases of the scan-result function and the state machine steps."""

from __future__ import annotations

from src.applications.use_cases import (
    CheckContentUseCase,
    HandleScanResultUseCase,
    IndexChunksUseCase,
    MarkFailedUseCase,
    MarkStagingUseCase,
    NormalizeDocumentUseCase,
    RegisterVersionUseCase,
)
from src.configs.settings import get_settings
from src.presenters.clients import (
    get_content_scanner,
    get_document_store,
    get_event_publisher,
    get_index_writer,
    get_object_storage,
    get_workflow,
)


def get_handle_scan_result_use_case() -> HandleScanResultUseCase:
    settings = get_settings()
    return HandleScanResultUseCase(
        get_object_storage(),
        get_document_store(),
        get_workflow(),
        raw_bucket=settings.RAW_BUCKET,
        quarantine_bucket=settings.QUARANTINE_BUCKET,
    )


def get_register_version_use_case() -> RegisterVersionUseCase:
    settings = get_settings()
    return RegisterVersionUseCase(
        get_document_store(), raw_bucket=settings.RAW_BUCKET, derived_bucket=settings.DERIVED_BUCKET
    )


def get_normalize_document_use_case() -> NormalizeDocumentUseCase:
    return NormalizeDocumentUseCase(get_object_storage())


def get_check_content_use_case() -> CheckContentUseCase:
    return CheckContentUseCase(
        get_object_storage(), get_content_scanner(), piece_chars=get_settings().SCAN_PIECE_CHARS
    )


def get_index_chunks_use_case() -> IndexChunksUseCase:
    return IndexChunksUseCase(get_object_storage(), get_index_writer())


def get_mark_staging_use_case() -> MarkStagingUseCase:
    return MarkStagingUseCase(get_document_store(), get_event_publisher())


def get_mark_failed_use_case() -> MarkFailedUseCase:
    return MarkFailedUseCase(get_document_store(), get_event_publisher())
