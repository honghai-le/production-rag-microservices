from __future__ import annotations

from src.applications.dtos import CheckSentenceRequest, CheckSentenceResponse
from src.domains import check_sentence


class CheckSentenceUseCase:
    """Runs on every streamed sentence: code only, no model call."""

    async def execute(self, request: CheckSentenceRequest) -> CheckSentenceResponse:
        result = check_sentence(request.sentence, request.passages)
        return CheckSentenceResponse(ok=result.ok, problems=result.problems)
