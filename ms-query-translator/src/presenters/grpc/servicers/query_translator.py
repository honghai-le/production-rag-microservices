from __future__ import annotations

from typing import Any

from rag.query_translator.v1 import query_translator_pb2 as pb2
from rag.query_translator.v1 import query_translator_pb2_grpc as pb2_grpc

from src.applications.dtos import SimpleQueryDTO, TranslateQueryRequest, TurnDTO
from src.presenters.grpc.dependencies import ServerState, get_translate_query_use_case
from src.presenters.grpc.error_mapping import map_errors


def _to_app_request(request: pb2.TranslateRequest) -> TranslateQueryRequest:
    return TranslateQueryRequest(
        interaction_id=request.interaction_id,
        message=request.message,
        history=tuple(TurnDTO(role=t.role, content=t.content) for t in request.history),
        has_attachments=request.has_attachments,
    )


def _to_proto(query: SimpleQueryDTO) -> pb2.SimpleQuery:
    return pb2.SimpleQuery(
        query=query.query,
        label=pb2.QueryLabel.Value(f"QUERY_LABEL_{query.label.value.upper()}"),
        language=query.language,
        topic=query.topic,
        needs_reasoning=query.needs_reasoning,
        reasoning_hints=[pb2.ReasoningHint.Value(f"REASONING_HINT_{h.value.upper()}") for h in query.reasoning_hints],
        faq_id=query.faq_id,
        faq_question=query.faq_question,
    )


class QueryTranslatorServicer(pb2_grpc.QueryTranslatorServiceServicer):  # type: ignore[misc]
    def __init__(self, state: ServerState) -> None:
        self._state = state

    @map_errors
    async def Translate(self, request: pb2.TranslateRequest, context: Any) -> pb2.TranslateResponse:  # noqa: N802
        use_case = get_translate_query_use_case(self._state)
        response = await use_case.execute(_to_app_request(request))
        return pb2.TranslateResponse(
            queries=[_to_proto(q) for q in response.queries],
            model=response.model,
            fallback_used=response.fallback_used,
            prompt_version=response.prompt_version,
            scope_version=response.scope_version,
            faq_version=response.faq_version,
        )
