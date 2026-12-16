"""EventBridge delivers the malware-scan result of each object in the landing bucket."""

from __future__ import annotations

from typing import Any

from src.applications.dtos import ScanResultRequest
from src.domains import ObjectLocation
from src.presenters.lambdas.dependencies import get_handle_scan_result_use_case
from src.presenters.lambdas.exception_handling import LambdaEvent, parse_event
from src.presenters.lambdas.models import ScanResultEventBody, ScanResultResultBody


def handle_scan_result(event: LambdaEvent, context: Any) -> dict[str, Any]:
    detail = parse_event(ScanResultEventBody, event).detail
    result = get_handle_scan_result_use_case().execute(
        ScanResultRequest(
            object=ObjectLocation(
                bucket=detail.s3_object_details.bucket_name, key=detail.s3_object_details.object_key
            ),
            scan_status=detail.scan_result_details.scan_result_status,
        )
    )
    return ScanResultResultBody(action=result.action, execution_arn=result.execution_arn).model_dump()
