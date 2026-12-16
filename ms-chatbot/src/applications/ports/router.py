from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from src.domains import LabeledQuery, RouteDecision, UserContext


@dataclass(frozen=True)
class RoutingResult:
    decisions: tuple[RouteDecision, ...]  # one per query, same order
    policy_version: str  # stored with the answer


class RouterPort(Protocol):
    async def route(
        self, queries: Sequence[LabeledQuery], user: UserContext, *, interaction_id: str
    ) -> RoutingResult:
        """Raise DependencyUnavailableError on failure."""
