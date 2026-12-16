from __future__ import annotations

from fastapi import APIRouter, Depends

from src.applications.dtos import GetConversationRequest
from src.applications.use_cases import GetConversationUseCase
from src.domains import UserContext
from src.presenters.apis.dependencies import get_conversation_use_case, get_current_user
from src.presenters.apis.models import ConversationResponseBody, ConversationTurnBody

router = APIRouter(prefix="/conversations", tags=["conversations"])


@router.get("/{conversation_id}", response_model=ConversationResponseBody)
async def get_conversation(
    conversation_id: str,
    user: UserContext = Depends(get_current_user),
    use_case: GetConversationUseCase = Depends(get_conversation_use_case),
) -> ConversationResponseBody:
    conversation = await use_case.execute(GetConversationRequest(conversation_id=conversation_id, user=user))
    return ConversationResponseBody(
        conversation_id=conversation.conversation_id,
        turns=[
            ConversationTurnBody(
                interaction_id=t.interaction_id,
                question=t.question,
                answer=t.answer,
                status=t.status,
                verified=t.verified,
            )
            for t in conversation.turns
        ],
    )
