from __future__ import annotations

from dataclasses import dataclass

from src.domains import LabeledQuery, RoutingDecision, UserContext


@dataclass(frozen=True)
class RouteQueriesRequest:
    interaction_id: str
    user: UserContext
    queries: tuple[LabeledQuery, ...]


@dataclass(frozen=True)
class RouteQueriesResponse:
    decisions: tuple[RoutingDecision, ...]
    policy_version: str
