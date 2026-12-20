"""One handler per state of statemachine/ingestion.asl.json. Exceptions propagate on purpose: Step Functions
retries or catches them by class name (ContentRejectedError, for example, goes straight to MarkFailed)."""

from __future__ import annotations

from typing import Any

from src.applications.dtos import MarkFailedRequest, NormalizeRequest, VersionContext, WorkflowStart
from src.domains import ArtifactPaths, DocumentMetadata, Reader
from src.presenters.lambdas.dependencies import (
    get_check_content_use_case,
    get_index_chunks_use_case,
    get_mark_failed_use_case,
    get_mark_staging_use_case,
    get_normalize_document_use_case,
    get_register_version_use_case,
)
from src.presenters.lambdas.exception_handling import LambdaEvent, parse_event
from src.presenters.lambdas.models import (
    BucketsBody,
    CheckContentResultBody,
    IndexChunksResultBody,
    MarkFailedEventBody,
    MetadataBody,
    NormalizeEventBody,
    NormalizeResultBody,
    ObjectLocationBody,
    PathsBody,
    StatusResultBody,
    VersionContextBody,
    WorkflowStartBody,
)


def handle_register_version(event: LambdaEvent, context: Any) -> dict[str, Any]:
    body = parse_event(WorkflowStartBody, event)
    result = get_register_version_use_case().execute(
        WorkflowStart(
            upload_id=body.upload_id, document_id=body.document_id, version=body.version, filename=body.filename
        )
    )
    return _context_body(result).model_dump()


def handle_normalize(event: LambdaEvent, context: Any) -> dict[str, Any]:
    body = parse_event(NormalizeEventBody, event)
    result = get_normalize_document_use_case().execute(
        NormalizeRequest(context=_context(body), parsed=body.parsed is not None, ocr=body.ocr is not None)
    )
    return NormalizeResultBody(
        canonical=ObjectLocationBody(bucket=result.canonical.bucket, key=result.canonical.key), blocks=result.blocks
    ).model_dump()


def handle_check_content(event: LambdaEvent, context: Any) -> dict[str, Any]:
    result = get_check_content_use_case().execute(_context(parse_event(VersionContextBody, event)))
    return CheckContentResultBody(allowed=result.allowed, pii_types=list(result.pii_types)).model_dump()


def handle_index_chunks(event: LambdaEvent, context: Any) -> dict[str, Any]:
    result = get_index_chunks_use_case().execute(_context(parse_event(VersionContextBody, event)))
    return IndexChunksResultBody(indexed=result.indexed).model_dump()


def handle_mark_staging(event: LambdaEvent, context: Any) -> dict[str, Any]:
    result = get_mark_staging_use_case().execute(_context(parse_event(VersionContextBody, event)))
    return StatusResultBody(status=result.status.value).model_dump()


def handle_mark_failed(event: LambdaEvent, context: Any) -> dict[str, Any]:
    body = parse_event(MarkFailedEventBody, event)
    result = get_mark_failed_use_case().execute(
        MarkFailedRequest(
            document_id=body.document_id,
            version=body.version,
            error_type=body.error.error if body.error else None,
            cause=body.error.cause if body.error else None,
        )
    )
    return StatusResultBody(status=result.status.value).model_dump()


def _context(body: VersionContextBody) -> VersionContext:
    return VersionContext(
        upload_id=body.upload_id,
        document_id=body.document_id,
        version=body.version,
        filename=body.filename,
        duplicate=body.duplicate,
        reader=Reader(body.reader),
        metadata=DocumentMetadata(
            title=body.metadata.title,
            tenant=body.metadata.tenant,
            access_groups=tuple(body.metadata.access_groups),
            owner=body.metadata.owner,
            language=body.metadata.language,
            valid_from=body.metadata.valid_from,
            valid_to=body.metadata.valid_to,
        ),
        raw_bucket=body.buckets.raw,
        derived_bucket=body.buckets.derived,
        paths=ArtifactPaths(**body.paths.model_dump()),
    )


def _context_body(context: VersionContext) -> VersionContextBody:
    metadata = context.metadata
    paths = context.paths
    return VersionContextBody(
        upload_id=context.upload_id,
        document_id=context.document_id,
        version=context.version,
        filename=context.filename,
        duplicate=context.duplicate,
        reader=context.reader.value,
        metadata=MetadataBody(
            title=metadata.title,
            tenant=metadata.tenant,
            access_groups=list(metadata.access_groups),
            owner=metadata.owner,
            language=metadata.language,
            valid_from=metadata.valid_from,
            valid_to=metadata.valid_to,
        ),
        buckets=BucketsBody(raw=context.raw_bucket, derived=context.derived_bucket),
        paths=PathsBody(
            raw=paths.raw,
            parsed=paths.parsed,
            ocr=paths.ocr,
            canonical=paths.canonical,
            chunks=paths.chunks,
            embeddings=paths.embeddings,
        ),
    )
