from __future__ import annotations

from fastapi import Request

from src.applications.use_cases import SubmitFeedbackUseCase


def get_submit_feedback_use_case(request: Request) -> SubmitFeedbackUseCase:
    return SubmitFeedbackUseCase(
        conversation_store=request.app.state.conversation_store,
        validator=request.app.state.validator,
    )
