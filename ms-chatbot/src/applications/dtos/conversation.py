from __future__ import annotations

from dataclasses import dataclass

from src.domains import UserContext


@dataclass(frozen=True)
class GetConversationRequest:
    conversation_id: str
    user: UserContext


@dataclass(frozen=True)
class ConversationTurnDTO:
    interaction_id: str
    question: str
    answer: str | None
    status: str  # received, running, answered, failed, cancelled
    verified: bool | None = None


@dataclass(frozen=True)
class ConversationDTO:
    conversation_id: str
    turns: tuple[ConversationTurnDTO, ...]
