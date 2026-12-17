from __future__ import annotations

from typing import Any

from rag.retriever.v1 import retriever_pb2, retriever_pb2_grpc

from src.applications.dtos import GetFaqAnswerRequest, RetrieveEvidenceRequest
from src.domains import Passage, UserContext
from src.presenters.dependencies import ServerState, get_faq_answer_use_case, get_retrieve_evidence_use_case
from src.presenters.grpc.error_mapping import map_errors


def _user(user: retriever_pb2.UserContext) -> UserContext:
    return UserContext(
        user_id=user.user_id, tenant=user.tenant, groups=tuple(user.groups), roles=tuple(user.roles)
    )


def _passage(passage: Passage) -> retriever_pb2.Passage:
    return retriever_pb2.Passage(
        chunk_id=passage.chunk_id,
        document_id=passage.document_id,
        document_version=passage.document_version,
        title=passage.title,
        text=passage.text,
        page=passage.page,
        source_uri=passage.source_uri,
        score=passage.score,
        matched_queries=list(passage.matched_queries),
    )


class RetrieverServicer(retriever_pb2_grpc.RetrieverServiceServicer):  # type: ignore[misc]
    def __init__(self, state: ServerState) -> None:
        self._state = state

    @map_errors
    async def Retrieve(  # noqa: N802
        self, request: retriever_pb2.RetrieveRequest, context: Any
    ) -> retriever_pb2.RetrieveResponse:
        evidence = await get_retrieve_evidence_use_case(self._state).execute(
            RetrieveEvidenceRequest(
                queries=tuple(request.queries),
                user=_user(request.user),
                top_n=request.top_n if request.HasField("top_n") else None,
            )
        )
        return retriever_pb2.RetrieveResponse(
            passages=[_passage(p) for p in evidence.passages],
            coverage=[
                retriever_pb2.QueryCoverage(query=c.query, best_score=c.best_score, sufficient=c.sufficient)
                for c in evidence.coverage
            ],
            sufficient=evidence.sufficient,
            index_version=evidence.index_version,
        )

    @map_errors
    async def GetFaqAnswer(  # noqa: N802
        self, request: retriever_pb2.GetFaqAnswerRequest, context: Any
    ) -> retriever_pb2.GetFaqAnswerResponse:
        answer = await get_faq_answer_use_case(self._state).execute(
            GetFaqAnswerRequest(faq_id=request.faq_id, user=_user(request.user))
        )
        return retriever_pb2.GetFaqAnswerResponse(
            faq_id=answer.faq_id, question=answer.question, answer=answer.answer, faq_version=answer.faq_version
        )
