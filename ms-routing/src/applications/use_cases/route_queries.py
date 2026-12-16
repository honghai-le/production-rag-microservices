from __future__ import annotations

from datetime import date

from src.applications.dtos import RouteQueriesRequest, RouteQueriesResponse
from src.applications.errors import InvalidInputError, PolicyUnavailableError
from src.applications.ports import PolicySourcePort
from src.domains import decide

MAX_QUERIES = 10


class RouteQueriesUseCase:
    """One routing decision per labeled query."""

    def __init__(self, policy_source: PolicySourcePort) -> None:
        self._policy_source = policy_source

    async def execute(self, request: RouteQueriesRequest) -> RouteQueriesResponse:
        if not 1 <= len(request.queries) <= MAX_QUERIES:
            raise InvalidInputError(f"Send between 1 and {MAX_QUERIES} queries.")

        policy = await self._policy_source.current()
        if policy is None:
            raise PolicyUnavailableError("No routing policy is loaded.")  # fail closed

        today = date.today()
        decisions = tuple(decide(query, request.user, policy, today=today) for query in request.queries)
        return RouteQueriesResponse(decisions=decisions, policy_version=policy.version)
