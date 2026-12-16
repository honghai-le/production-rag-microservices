"""Invoked by the ms-ingestion state machine (the ReadWithOcr step)."""

from __future__ import annotations

from typing import Any

from src.applications.dtos import ProcessFileRequest
from src.domains import ObjectLocation
from src.presenters.lambdas.dependencies import get_process_file_use_case, get_state
from src.presenters.lambdas.exception_handling import LambdaEvent, parse_event
from src.presenters.lambdas.models import ObjectLocationBody, OcrEventBody, OcrResultBody


def handle_ocr(event: LambdaEvent, context: Any) -> dict[str, Any]:
    body = parse_event(OcrEventBody, event)
    use_case = get_process_file_use_case(get_state())
    result = use_case.execute(
        ProcessFileRequest(
            document_id=body.document_id,
            document_version=body.document_version,
            source=ObjectLocation(bucket=body.source.bucket, key=body.source.key),
            output=ObjectLocation(bucket=body.output.bucket, key=body.output.key),
            pages=tuple(body.pages),
        )
    )
    return OcrResultBody(
        output=ObjectLocationBody(bucket=result.output.bucket, key=result.output.key),
        pages=result.pages,
        method=result.method.value,
        model=result.model,
        prompt_version=result.prompt_version,
    ).model_dump()
