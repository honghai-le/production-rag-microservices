from __future__ import annotations

from fastapi import Request

from src.applications.use_cases import GetConversationUseCase


def get_conversation_use_case(request: Request) -> GetConversationUseCase:
    return GetConversationUseCase(
        conversation_store=request.app.state.conversation_store,
        guardrail=request.app.state.guardrail,
    )
