from __future__ import annotations

from pydantic import BaseModel, Field


class ChatRequestBody(BaseModel):
    conversation_id: str | None = Field(default=None, description="Omit to start a new conversation.")
    message: str = Field(..., min_length=1, max_length=8000, description="The user's question, as typed.")
    attachment_ids: list[str] = Field(
        default_factory=list, max_length=5, description="Files attached to this question."
    )
