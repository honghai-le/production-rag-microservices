from __future__ import annotations

from dataclasses import dataclass

from src.domains import UserContext


@dataclass(frozen=True)
class ChatRequest:
    interaction_id: str
    conversation_id: str
    user: UserContext
    message: str  # raw: only ms-guardrail reads it, everything after uses the masked text
    attachment_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class ReplayEventsRequest:
    interaction_id: str
    user: UserContext
    after: int = 0  # the last seq the client received (SSE Last-Event-ID)


@dataclass(frozen=True)
class CancelChatRequest:
    interaction_id: str
    user: UserContext
