"""KnowledgeProbePort over ms-retriever's Retrieve: coverage per query, never passage text."""

from __future__ import annotations

from collections.abc import Sequence

import grpc
from rag.retriever.v1 import retriever_pb2 as pb2
from rag.retriever.v1 import retriever_pb2_grpc as pb2_grpc

from src.applications.errors import DependencyUnavailableError
from src.domains import KnowledgeProbe, UserContext, coverage_of

from .channel import create_channel

SERVICE = "rag.retriever.v1.RetrieverService"


class GrpcKnowledgeProbe:
    """Runs the real hybrid search with a small top_n and keeps only the verdict and document titles.

    The search is the one ms-chatbot runs later (same filters by user context), so a verdict here
    matches what the answer will have. Passage text is dropped here and never reaches the model.
    """

    def __init__(self, target: str, *, timeout: float, top_n: int, max_message_bytes: int) -> None:
        self._channel = create_channel(target, service=SERVICE, max_message_bytes=max_message_bytes)
        self._stub = pb2_grpc.RetrieverServiceStub(self._channel)
        self._timeout = timeout
        self._top_n = top_n

    async def probe(
        self, queries: Sequence[str], user: UserContext, *, interaction_id: str
    ) -> tuple[KnowledgeProbe, ...]:
        request = pb2.RetrieveRequest(
            interaction_id=interaction_id,
            user=pb2.UserContext(
                user_id=user.user_id, tenant=user.tenant, groups=list(user.groups), roles=list(user.roles)
            ),
            queries=list(queries),
            top_n=self._top_n,
        )
        try:
            response = await self._stub.Retrieve(
                request, timeout=self._timeout, metadata=(("x-request-id", interaction_id),)
            )
        except grpc.aio.AioRpcError as exc:
            raise DependencyUnavailableError(
                "The knowledge base did not answer.", detail={"status": exc.code().name}, cause=exc
            ) from exc

        matched: dict[int, int] = {}
        titles: dict[int, list[str]] = {}
        for passage in response.passages:  # best first
            for index in passage.matched_queries:
                matched[index] = matched.get(index, 0) + 1
                found = titles.setdefault(index, [])
                if passage.title and passage.title not in found:
                    found.append(passage.title)
        return tuple(
            KnowledgeProbe(
                query=coverage.query,
                coverage=coverage_of(sufficient=coverage.sufficient, matched_passages=matched.get(index, 0)),
                best_score=coverage.best_score,
                titles=tuple(titles.get(index, ())),
            )
            for index, coverage in enumerate(response.coverage)
        )

    async def close(self) -> None:
        await self._channel.close()
