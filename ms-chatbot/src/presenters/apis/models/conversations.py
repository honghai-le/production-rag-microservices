from __future__ import annotations

from pydantic import BaseModel


class ConversationTurnBody(BaseModel):
    interaction_id: str
    question: str
    answer: str | None
    status: str
    verified: bool | None = None


class ConversationResponseBody(BaseModel):
    conversation_id: str
    turns: list[ConversationTurnBody]
