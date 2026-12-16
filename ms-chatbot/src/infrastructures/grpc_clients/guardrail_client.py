"""GuardrailPort over gRPC. Any failure, a missed deadline included, raises: safety fails closed."""

from __future__ import annotations

from collections.abc import Sequence

import grpc
from rag.guardrail.v1 import guardrail_pb2 as pb2
from rag.guardrail.v1 import guardrail_pb2_grpc as pb2_grpc

from src.applications.errors import GuardrailUnavailableError
from src.applications.ports import InputCheckResult, OutputCheckResult
from src.infrastructures.grpc_clients.channel import create_channel, outgoing_metadata

SERVICE = "rag.guardrail.v1.GuardrailService"


class GrpcGuardrailClient:
    def __init__(self, target: str, *, timeout: float, max_message_bytes: int) -> None:
        self._channel = create_channel(target, service=SERVICE, max_message_bytes=max_message_bytes)
        self._stub = pb2_grpc.GuardrailServiceStub(self._channel)
        self._timeout = timeout

    async def check_input(self, text: str, *, interaction_id: str) -> InputCheckResult:
        request = pb2.CheckInputRequest(interaction_id=interaction_id, text=text)
        try:
            response = await self._stub.CheckInput(request, timeout=self._timeout, metadata=outgoing_metadata())
        except grpc.aio.AioRpcError as exc:
            raise _unavailable("CheckInput", exc) from exc
        return InputCheckResult(
            allowed=response.verdict == pb2.VERDICT_ALLOWED,
            masked_text=response.masked_text if response.HasField("masked_text") else None,
            reasons=tuple(response.reasons),
        )

    async def check_output(self, sentence: str, *, interaction_id: str) -> OutputCheckResult:
        request = pb2.CheckOutputRequest(interaction_id=interaction_id, text=sentence)
        try:
            response = await self._stub.CheckOutput(request, timeout=self._timeout, metadata=outgoing_metadata())
        except grpc.aio.AioRpcError as exc:
            raise _unavailable("CheckOutput", exc) from exc
        return OutputCheckResult(allowed=response.verdict == pb2.VERDICT_ALLOWED, reasons=tuple(response.reasons))

    async def unmask(self, text: str, *, interaction_id: str, allowed_types: Sequence[str]) -> str:
        request = pb2.UnmaskRequest(interaction_id=interaction_id, text=text, allowed_types=list(allowed_types))
        try:
            response = await self._stub.Unmask(request, timeout=self._timeout, metadata=outgoing_metadata())
        except grpc.aio.AioRpcError as exc:
            raise _unavailable("Unmask", exc) from exc
        return str(response.text)

    async def close(self) -> None:
        await self._channel.close()


def _unavailable(method: str, exc: grpc.aio.AioRpcError) -> GuardrailUnavailableError:
    return GuardrailUnavailableError(f"ms-guardrail {method} failed.", detail={"status": exc.code().name}, cause=exc)
