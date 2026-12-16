from __future__ import annotations

from src.applications.dtos import CancelChatRequest
from src.applications.errors import NotFoundError
from src.applications.ports import ConversationStorePort


class CancelChatUseCase:
    """Sets a flag the running answer checks between sentences."""

    def __init__(self, conversation_store: ConversationStorePort) -> None:
        self._store = conversation_store

    async def execute(self, request: CancelChatRequest) -> None:
        if await self._store.owner_of(request.interaction_id) != request.user.user_id:
            raise NotFoundError("Interaction not found.")  # 404, not 403: do not reveal it exists
        await self._store.request_cancel(request.interaction_id)
