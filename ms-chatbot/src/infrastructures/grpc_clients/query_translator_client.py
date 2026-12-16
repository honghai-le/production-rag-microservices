"""QueryTranslatorPort over gRPC."""

from __future__ import annotations

from collections.abc import Sequence

import grpc
from rag.query_translator.v1 import query_translator_pb2 as pb2
from rag.query_translator.v1 import query_translator_pb2_grpc as pb2_grpc

from src.applications.errors import DependencyUnavailableError
from src.domains import LabeledQuery, Turn
from src.infrastructures.grpc_clients.channel import create_channel, outgoing_metadata

SERVICE = "rag.query_translator.v1.QueryTranslatorService"
LABEL_PREFIX = "QUERY_LABEL_"


class GrpcQueryTranslatorClient:
    def __init__(self, target: str, *, timeout: float, max_message_bytes: int) -> None:
        self._channel = create_channel(target, service=SERVICE, max_message_bytes=max_message_bytes)
        self._stub = pb2_grpc.QueryTranslatorServiceStub(self._channel)
        self._timeout = timeout

    async def translate(
        self, message: str, history: Sequence[Turn], *, has_attachments: bool, interaction_id: str
    ) -> list[LabeledQuery]:
        request = pb2.TranslateRequest(
            interaction_id=interaction_id,
            message=message,
            history=[pb2.Turn(role=t.role, content=t.content) for t in history],
            has_attachments=has_attachments,
        )
        try:
            response = await self._stub.Translate(request, timeout=self._timeout, metadata=outgoing_metadata())
        except grpc.aio.AioRpcError as exc:
            raise DependencyUnavailableError(
                "ms-query-translator Translate failed.", detail={"status": exc.code().name}, cause=exc
            ) from exc
        return [
            LabeledQuery(
                query=q.query,
                # QUERY_LABEL_KNOWLEDGE_QUESTION -> "knowledge_question", the value ms-routing's policy uses.
                label=pb2.QueryLabel.Name(q.label).removeprefix(LABEL_PREFIX).lower(),
                language=q.language if q.HasField("language") else None,
            )
            for q in response.queries
        ]

    async def close(self) -> None:
        await self._channel.close()
