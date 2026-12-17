from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Mapping
from typing import Any, Literal, Protocol

from src.applications.dtos import ConversationTurnDTO
from src.domains import ConversationState, StreamEvent, Turn, UserContext


@dataclass(frozen=True)
class AnswerRecord:
    """What is stored with every answer, so it can be explained and audited later."""

    answer_masked: str
    actions: tuple[str, ...]  # one per query, e.g. ("answer_faq", "search")
    chunk_ids: tuple[str, ...]
    verified: bool | None
    model: str | None
    prompt_version: str
    index_version: str | None
    policy_version: str | None = None
    faq_ids: tuple[str, ...] = ()
    handoff_id: str | None = None


class ConversationStorePort(Protocol):
    async def save_question(self, interaction_id: str, conversation_id: str, user: UserContext) -> None: ...

    async def save_masked_question(self, interaction_id: str, masked: str) -> None: ...

    async def save_answer(self, interaction_id: str, record: AnswerRecord) -> None: ...

    async def save_checkpoint(self, interaction_id: str, stage: str, data: Mapping[str, Any]) -> None:
        """What a stage decided (translated, routed, answered), for audits and evaluation."""

    async def conversation_state(self, conversation_id: str) -> ConversationState:
        """A new conversation starts from ConversationState()."""

    async def save_conversation_state(self, conversation_id: str, state: ConversationState) -> None: ...

    async def recent_turns(self, conversation_id: str, *, limit: int) -> list[Turn]:
        """Masked turns, oldest first."""

    async def conversation_turns(self, conversation_id: str, *, user_id: str) -> list[ConversationTurnDTO]:
        """The user's own turns; empty when the conversation is not theirs."""

    async def owner_of(self, interaction_id: str) -> str | None: ...

    async def request_cancel(self, interaction_id: str) -> None: ...

    async def is_cancelled(self, interaction_id: str) -> bool: ...

    async def save_feedback(
        self, interaction_id: str, *, rating: Literal["up", "down"], comment: str | None
    ) -> None: ...


class EventLogPort(Protocol):
    async def append(self, interaction_id: str, event: StreamEvent) -> int:
        """Store the event for reconnects and replays; return its sequence number."""

    async def events_after(self, interaction_id: str, after: int) -> list[StreamEvent]: ...


class AnswerCachePort(Protocol):
    """Verified answers only. Implementations swallow their own errors: a failure is a miss."""

    async def get(self, key: str) -> list[StreamEvent] | None: ...

    async def put(self, key: str, events: list[StreamEvent]) -> None: ...
