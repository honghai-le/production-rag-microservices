"""Invoked by the ms-ingestion state machine (the Chunk step) with S3 locations; returns counts."""

from __future__ import annotations

from typing import Any

from src.applications.dtos import ChunkDocumentRequest
from src.domains import ObjectLocation
from src.presenters.lambdas.dependencies import get_chunk_document_use_case, get_state
from src.presenters.lambdas.exception_handling import LambdaEvent, parse_event
from src.presenters.lambdas.models import ChunkEventBody, ChunkResultBody, ObjectLocationBody


def handle_chunk(event: LambdaEvent, context: Any) -> dict[str, Any]:
    body = parse_event(ChunkEventBody, event)
    use_case = get_chunk_document_use_case(get_state())
    result = use_case.execute(
        ChunkDocumentRequest(
            document=ObjectLocation(bucket=body.document.bucket, key=body.document.key),
            output=ObjectLocation(bucket=body.output.bucket, key=body.output.key),
        )
    )
    return ChunkResultBody(
        output=ObjectLocationBody(bucket=result.output.bucket, key=result.output.key),
        chunks=result.chunks,
        strategy_version=result.strategy_version,
    ).model_dump()
