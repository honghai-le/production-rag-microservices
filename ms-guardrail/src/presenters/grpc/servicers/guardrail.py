from __future__ import annotations

from typing import Any

from rag.guardrail.v1 import guardrail_pb2 as pb2
from rag.guardrail.v1 import guardrail_pb2_grpc as pb2_grpc

from src.applications.dtos import CheckInputRequest, CheckOutputRequest, ScanContentRequest, UnmaskRequest
from src.domains import Verdict
from src.presenters.grpc.dependencies import (
    ServerState,
    get_check_input_use_case,
    get_check_output_use_case,
    get_scan_content_use_case,
    get_unmask_use_case,
)
from src.presenters.grpc.error_mapping import map_errors

VERDICTS = {Verdict.ALLOWED: pb2.VERDICT_ALLOWED, Verdict.BLOCKED: pb2.VERDICT_BLOCKED}


class GuardrailServicer(pb2_grpc.GuardrailServiceServicer):  # type: ignore[misc]
    """Any error status makes the caller fail closed, so errors are never turned into ALLOWED here."""

    def __init__(self, state: ServerState) -> None:
        self._state = state

    @map_errors
    async def CheckInput(self, request: pb2.CheckInputRequest, context: Any) -> pb2.CheckInputResponse:  # noqa: N802
        result = await get_check_input_use_case(self._state).execute(
            CheckInputRequest(interaction_id=request.interaction_id, text=request.text)
        )
        return pb2.CheckInputResponse(
            verdict=VERDICTS[result.verdict], reasons=list(result.reasons), masked_text=result.masked_text
        )

    @map_errors
    async def CheckOutput(self, request: pb2.CheckOutputRequest, context: Any) -> pb2.CheckOutputResponse:  # noqa: N802
        result = await get_check_output_use_case(self._state).execute(
            CheckOutputRequest(interaction_id=request.interaction_id, text=request.text)
        )
        return pb2.CheckOutputResponse(verdict=VERDICTS[result.verdict], reasons=list(result.reasons))

    @map_errors
    async def Unmask(self, request: pb2.UnmaskRequest, context: Any) -> pb2.UnmaskResponse:  # noqa: N802
        result = await get_unmask_use_case(self._state).execute(
            UnmaskRequest(
                interaction_id=request.interaction_id,
                text=request.text,
                allowed_types=frozenset(request.allowed_types),
            )
        )
        return pb2.UnmaskResponse(text=result.text)

    @map_errors
    async def ScanContent(self, request: pb2.ScanContentRequest, context: Any) -> pb2.ScanContentResponse:  # noqa: N802
        result = await get_scan_content_use_case(self._state).execute(
            ScanContentRequest(document_id=request.document_id, text=request.text)
        )
        return pb2.ScanContentResponse(
            verdict=VERDICTS[result.verdict], reasons=list(result.reasons), pii_types=list(result.pii_types)
        )
