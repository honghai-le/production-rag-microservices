from __future__ import annotations

from dataclasses import dataclass

from src.domains import ConversationState, Query, QueryDecision, Turn, TurnDecision, UserContext


@dataclass(frozen=True)
class RouteQueriesRequest:
    interaction_id: str
    user: UserContext
    masked_message: str
    queries: tuple[Query, ...]
    history: tuple[Turn, ...] = ()
    state: ConversationState = ConversationState()


@dataclass(frozen=True)
class RouteQueriesResponse:
    policy_version: str
    scope_version: str
    turn: TurnDecision
    parts: tuple[QueryDecision, ...]  # one per query, in the request's order
    model_id: str | None = None  # set when the reasoning tier ran
    prompt_version: str | None = None
    degraded: bool = False
