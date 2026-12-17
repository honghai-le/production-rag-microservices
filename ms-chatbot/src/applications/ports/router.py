from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from src.domains import ConversationState, QueryDecision, SimpleQuery, Turn, TurnDecision, UserContext


@dataclass(frozen=True)
class RouteInput:
    interaction_id: str
    user: UserContext
    masked_message: str
    queries: Sequence[SimpleQuery]
    history: Sequence[Turn]
    state: ConversationState


@dataclass(frozen=True)
class RoutingResult:
    turn: TurnDecision
    parts: tuple[QueryDecision, ...]  # one per query, same order
    policy_version: str  # stored with the answer
    scope_version: str
    degraded: bool = False
    model_id: str | None = None
    prompt_version: str | None = None


class RouterPort(Protocol):
    async def route(self, request: RouteInput) -> RoutingResult:
        """Raise DependencyUnavailableError on failure: the turn then goes to a person."""
