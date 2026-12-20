from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from src.applications.ports.router import RoutingResult
from src.domains import ConversationState, SimpleQuery, Turn, UserContext


@dataclass(frozen=True)
class PlanInput:
    interaction_id: str
    user: UserContext
    masked_message: str
    history: Sequence[Turn]
    state: ConversationState
    has_attachments: bool


@dataclass(frozen=True)
class TurnPlan:
    """What ms-query-translator and ms-routing return together, from one ms-orchestrator call."""

    queries: tuple[SimpleQuery, ...]  # question ids q1, q2, ... as the orchestrator set them
    routing: RoutingResult  # one part per query, same order
    faq_version: str


class OrchestratorPort(Protocol):
    async def plan_turn(self, request: PlanInput) -> TurnPlan:
        """Raise DependencyUnavailableError on failure: the turn then goes to a person."""
