from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from src.domains import KnowledgeProbe, UserContext


class KnowledgeProbePort(Protocol):
    async def probe(
        self, queries: Sequence[str], user: UserContext, *, interaction_id: str
    ) -> tuple[KnowledgeProbe, ...]:
        """How well the knowledge base covers each query, for this user's documents only.

        One result per query as searched, in order. Raise DependencyUnavailableError when the
        knowledge base cannot be reached.
        """
