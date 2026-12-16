from __future__ import annotations

from src.applications.dtos import SubmitFeedbackRequest
from src.applications.errors import NotFoundError
from src.applications.ports import ConversationStorePort, ValidatorPort


class SubmitFeedbackUseCase:
    def __init__(self, conversation_store: ConversationStorePort, validator: ValidatorPort) -> None:
        self._store = conversation_store
        self._validator = validator

    async def execute(self, request: SubmitFeedbackRequest) -> None:
        if await self._store.owner_of(request.interaction_id) != request.user.user_id:
            raise NotFoundError("Interaction not found.")
        await self._store.save_feedback(request.interaction_id, rating=request.rating, comment=request.comment)
        # ms-validator records the metric and queues thumbs-down answers for review.
        await self._validator.submit_feedback(request.interaction_id, rating=request.rating, comment=request.comment)
