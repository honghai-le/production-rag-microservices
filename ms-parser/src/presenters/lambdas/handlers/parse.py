"""Invoked by the ms-ingestion state machine (the Parse step)."""

from __future__ import annotations

from typing import Any

from src.applications.dtos import ParseFileRequest
from src.domains import ObjectLocation
from src.presenters.lambdas.dependencies import get_parse_file_use_case, get_state
from src.presenters.lambdas.exception_handling import LambdaEvent, parse_event
from src.presenters.lambdas.models import ObjectLocationBody, ParseEventBody, ParseResultBody


def handle_parse(event: LambdaEvent, context: Any) -> dict[str, Any]:
    body = parse_event(ParseEventBody, event)
    use_case = get_parse_file_use_case(get_state())
    result = use_case.execute(
        ParseFileRequest(
            document_id=body.document_id,
            document_version=body.document_version,
            source=ObjectLocation(bucket=body.source.bucket, key=body.source.key),
            filename=body.source.filename,
            output=ObjectLocation(bucket=body.output.bucket, key=body.output.key),
            metadata=body.metadata,
        )
    )
    return ParseResultBody(
        output=ObjectLocationBody(bucket=result.output.bucket, key=result.output.key),
        kind=result.kind.value,
        pages=result.pages,
        pages_for_ocr=list(result.pages_for_ocr),
    ).model_dump()
