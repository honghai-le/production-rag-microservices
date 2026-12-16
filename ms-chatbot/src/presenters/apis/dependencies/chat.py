from __future__ import annotations

from fastapi import Request

from src.applications.use_cases import (
    CancelChatUseCase,
    ChatUseCase,
    ReplayEventsUseCase,
    RetrieveEvidenceUseCase,
)
from src.configs.settings import get_settings


def get_retrieve_evidence_use_case(request: Request) -> RetrieveEvidenceUseCase:
    settings = get_settings()
    return RetrieveEvidenceUseCase(
        embedder=request.app.state.embedder,
        index=request.app.state.knowledge_index,
        reranker=request.app.state.reranker,
        candidates_per_query=settings.CANDIDATES_PER_QUERY,
        top_n=settings.RERANK_TOP_N,
        min_rerank_score=settings.MIN_RERANK_SCORE,
    )


def get_chat_use_case(request: Request) -> ChatUseCase:
    state = request.app.state
    return ChatUseCase(
        guardrail=state.guardrail,
        translator=state.query_translator,
        router=state.routing,
        retriever=get_retrieve_evidence_use_case(request),
        answer_model=state.answer_model,
        validator=state.validator,
        conversation_store=state.conversation_store,
        event_log=state.event_log,
        answer_cache=state.answer_cache,
        history_turns=get_settings().HISTORY_TURNS,
    )


def get_replay_events_use_case(request: Request) -> ReplayEventsUseCase:
    return ReplayEventsUseCase(
        conversation_store=request.app.state.conversation_store,
        event_log=request.app.state.event_log,
    )


def get_cancel_chat_use_case(request: Request) -> CancelChatUseCase:
    return CancelChatUseCase(conversation_store=request.app.state.conversation_store)
