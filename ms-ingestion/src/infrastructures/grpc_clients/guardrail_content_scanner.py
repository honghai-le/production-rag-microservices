"""ContentScannerPort over gRPC: ms-guardrail ScanContent. Any failure raises, so the step fails closed and retries."""

from __future__ import annotations

import grpc
from rag.guardrail.v1 import guardrail_pb2 as pb2
from rag.guardrail.v1 import guardrail_pb2_grpc as pb2_grpc

from src.applications.errors import DependencyUnavailableError
from src.applications.ports import ContentScanResult
from src.infrastructures.grpc_clients.channel import create_channel

SERVICE = "rag.guardrail.v1.GuardrailService"


class GrpcGuardrailContentScanner:
    def __init__(self, target: str, *, timeout: float, max_message_bytes: int) -> None:
        self._channel = create_channel(target, service=SERVICE, max_message_bytes=max_message_bytes)
        self._stub = pb2_grpc.GuardrailServiceStub(self._channel)
        self._timeout = timeout

    def scan(self, document_id: str, text: str) -> ContentScanResult:
        request = pb2.ScanContentRequest(document_id=document_id, text=text)
        try:
            response = self._stub.ScanContent(request, timeout=self._timeout)
        except grpc.RpcError as exc:
            status = exc.code().name if isinstance(exc, grpc.Call) else "UNKNOWN"
            raise DependencyUnavailableError(
                "ms-guardrail ScanContent failed.", detail={"status": status}, cause=exc
            ) from exc
        return ContentScanResult(
            allowed=response.verdict == pb2.VERDICT_ALLOWED,
            reasons=tuple(response.reasons),
            pii_types=tuple(response.pii_types),
        )

    def close(self) -> None:
        self._channel.close()
