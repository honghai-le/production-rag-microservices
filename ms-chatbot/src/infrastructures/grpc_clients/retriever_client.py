"""RetrieverPort over gRPC."""

from __future__ import annotations

from collections.abc import Sequence

import grpc
from rag.retriever.v1 import retriever_pb2 as pb2
from rag.retriever.v1 import retriever_pb2_grpc as pb2_grpc

from src.applications.errors import DependencyUnavailableError
from src.domains import Evidence, FaqAnswer, Passage, QueryCoverage, UserContext
from src.infrastructures.grpc_clients.channel import create_channel, outgoing_metadata

SERVICE = "rag.retriever.v1.RetrieverService"


def _user(user: UserContext) -> pb2.UserContext:
    return pb2.UserContext(user_id=user.user_id, tenant=user.tenant, groups=list(user.groups), roles=list(user.roles))


class GrpcRetrieverClient:
    def __init__(self, target: str, *, timeout: float, max_message_bytes: int) -> None:
        self._channel = create_channel(target, service=SERVICE, max_message_bytes=max_message_bytes)
        self._stub = pb2_grpc.RetrieverServiceStub(self._channel)
        self._timeout = timeout

    async def retrieve(
        self, queries: Sequence[str], user: UserContext, *, top_n: int, interaction_id: str
    ) -> Evidence:
        request = pb2.RetrieveRequest(
            interaction_id=interaction_id, user=_user(user), queries=list(queries), top_n=top_n
        )
        try:
            response = await self._stub.Retrieve(request, timeout=self._timeout, metadata=outgoing_metadata())
        except grpc.aio.AioRpcError as exc:
            raise DependencyUnavailableError(
                "ms-retriever Retrieve failed.", detail={"status": exc.code().name}, cause=exc
            ) from exc
        return Evidence(
            passages=tuple(
                Passage(
                    chunk_id=p.chunk_id,
                    document_id=p.document_id,
                    document_version=p.document_version,
                    title=p.title,
                    text=p.text,
                    page=p.page if p.HasField("page") else None,
                    source_uri=p.source_uri,
                    score=p.score,
                    matched_queries=tuple(p.matched_queries),
                )
                for p in response.passages
            ),
            coverage=tuple(
                QueryCoverage(query=c.query, best_score=c.best_score, sufficient=c.sufficient)
                for c in response.coverage
            ),
            sufficient=response.sufficient,
            index_version=response.index_version,
        )

    async def get_faq_answer(self, faq_id: str, user: UserContext, *, interaction_id: str) -> FaqAnswer | None:
        request = pb2.GetFaqAnswerRequest(interaction_id=interaction_id, user=_user(user), faq_id=faq_id)
        try:
            response = await self._stub.GetFaqAnswer(request, timeout=self._timeout, metadata=outgoing_metadata())
        except grpc.aio.AioRpcError as exc:
            if exc.code() is grpc.StatusCode.NOT_FOUND:
                return None  # unknown, expired or not for this user: the use case searches instead
            raise DependencyUnavailableError(
                "ms-retriever GetFaqAnswer failed.", detail={"status": exc.code().name}, cause=exc
            ) from exc
        return FaqAnswer(
            faq_id=response.faq_id,
            question=response.question,
            answer=response.answer,
            faq_version=response.faq_version,
        )

    async def close(self) -> None:
        await self._channel.close()
