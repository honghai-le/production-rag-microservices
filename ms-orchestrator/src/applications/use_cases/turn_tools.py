from __future__ import annotations

from collections.abc import Sequence

from src.applications.errors import InvalidInputError
from src.applications.ports import KnowledgeProbePort
from src.domains import KnowledgeProbe, UserContext, clean_queries


class TurnTools:
    """PlanningTools for one turn: lookups run as the turn's user, within the turn's limits.

    The model only writes queries. The user context, and so which documents are searched, comes from
    the request, never from the model.
    """

    def __init__(
        self,
        probe: KnowledgeProbePort,
        *,
        user: UserContext,
        interaction_id: str,
        max_queries_per_lookup: int,
        max_lookups: int,
    ) -> None:
        self._probe = probe
        self._user = user
        self._interaction_id = interaction_id
        self._max_queries = max_queries_per_lookup
        self._lookups_left = max_lookups

    async def probe_knowledge(self, queries: Sequence[str]) -> tuple[KnowledgeProbe, ...]:
        # The messages below go back to the model as the tool's error, so they say what to do next.
        cleaned = clean_queries(queries, limit=self._max_queries)
        if not cleaned:
            raise InvalidInputError("Give at least one non-empty search query.")
        if self._lookups_left <= 0:
            raise InvalidInputError("No lookups are left for this message. Submit the plan now.")
        self._lookups_left -= 1
        return await self._probe.probe(cleaned, self._user, interaction_id=self._interaction_id)
