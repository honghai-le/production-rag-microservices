from __future__ import annotations

from src.applications.dtos import ConversationDTO, GetConversationRequest
from src.applications.errors import NotFoundError
from src.applications.ports import ConversationStorePort, GuardrailPort


class GetConversationUseCase:
    def __init__(self, conversation_store: ConversationStorePort, guardrail: GuardrailPort) -> None:
        self._store = conversation_store
        self._guardrail = guardrail

    async def execute(self, request: GetConversationRequest) -> ConversationDTO:
        turns = await self._store.conversation_turns(request.conversation_id, user_id=request.user.user_id)
        if not turns:
            raise NotFoundError("Conversation not found.")
        # TODO: unmask questions and answers with self._guardrail.unmask (the user's own values).
        return ConversationDTO(conversation_id=request.conversation_id, turns=tuple(turns))
