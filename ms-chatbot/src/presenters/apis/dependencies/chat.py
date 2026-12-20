from __future__ import annotations

from fastapi import Request

from src.applications.use_cases import CancelChatUseCase, ChatUseCase, ReplayEventsUseCase
from src.configs.settings import get_settings


def get_chat_use_case(request: Request) -> ChatUseCase:
    state = request.app.state
    settings = get_settings()
    return ChatUseCase(
        guardrail=state.guardrail,
        translator=state.query_translator,
        router=state.routing,
        retriever=state.retriever,
        answer_model=state.answer_model,
        validator=state.validator,
        case_intake=state.case_intake,
        conversation_store=state.conversation_store,
        event_log=state.event_log,
        answer_cache=state.answer_cache,
        history_turns=settings.HISTORY_TURNS,
        retrieve_top_n=settings.RETRIEVE_TOP_N,
        routing_timeout_seconds=settings.ROUTING_TIMEOUT_SECONDS,
        speculative_search=settings.SPECULATIVE_SEARCH,
        default_queue=settings.DEFAULT_HANDOFF_QUEUE,
        orchestrator=state.orchestrator,
        orchestrator_timeout_seconds=settings.ORCHESTRATOR_TIMEOUT_SECONDS,
    )


def get_replay_events_use_case(request: Request) -> ReplayEventsUseCase:
    return ReplayEventsUseCase(
        conversation_store=request.app.state.conversation_store,
        event_log=request.app.state.event_log,
    )


def get_cancel_chat_use_case(request: Request) -> CancelChatUseCase:
    return CancelChatUseCase(conversation_store=request.app.state.conversation_store)
