"""QueryTranslatorPort over gRPC."""

from __future__ import annotations

from collections.abc import Sequence

import grpc
from rag.query_translator.v1 import query_translator_pb2 as pb2
from rag.query_translator.v1 import query_translator_pb2_grpc as pb2_grpc

from src.applications.errors import DependencyUnavailableError
from src.applications.ports import Translation
from src.domains import SimpleQuery, Turn
from src.infrastructures.grpc_clients.channel import create_channel, outgoing_metadata

SERVICE = "rag.query_translator.v1.QueryTranslatorService"


def _name(enum: object, prefix: str, value: int) -> str:
    # QUERY_LABEL_KNOWLEDGE_QUESTION -> "knowledge_question": the text value ms-routing reads.
    return enum.Name(value).removeprefix(prefix).lower()  # type: ignore[attr-defined]


class GrpcQueryTranslatorClient:
    def __init__(self, target: str, *, timeout: float, max_message_bytes: int) -> None:
        self._channel = create_channel(target, service=SERVICE, max_message_bytes=max_message_bytes)
        self._stub = pb2_grpc.QueryTranslatorServiceStub(self._channel)
        self._timeout = timeout

    async def translate(
        self, message: str, history: Sequence[Turn], *, has_attachments: bool, interaction_id: str
    ) -> Translation:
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
        if not response.queries:
            raise DependencyUnavailableError("ms-query-translator returned no queries.")
        return Translation(
            queries=tuple(self._query(f"q{number}", q) for number, q in enumerate(response.queries, start=1)),
            model=response.model,
            prompt_version=response.prompt_version,
            scope_version=response.scope_version,
            faq_version=response.faq_version,
            fallback_used=response.fallback_used,
        )

    @staticmethod
    def _query(question_id: str, q: pb2.SimpleQuery) -> SimpleQuery:
        return SimpleQuery(
            question_id=question_id,
            query=q.query,
            label=_name(pb2.QueryLabel, "QUERY_LABEL_", q.label),
            topic=q.topic or "other",
            needs_reasoning=q.needs_reasoning,
            reasoning_hints=tuple(_name(pb2.ReasoningHint, "REASONING_HINT_", h) for h in q.reasoning_hints),
            faq_id=q.faq_id if q.HasField("faq_id") else None,
            faq_question=q.faq_question if q.HasField("faq_question") else None,
            language=q.language if q.HasField("language") else None,
        )

    async def close(self) -> None:
        await self._channel.close()
