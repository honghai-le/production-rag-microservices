from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from src.domains import Evidence, FaqAnswer, UserContext


class RetrieverPort(Protocol):
    """ms-retriever. The user context goes with every call: it builds the access filter."""

    async def retrieve(
        self, queries: Sequence[str], user: UserContext, *, top_n: int, interaction_id: str
    ) -> Evidence:
        """Raise DependencyUnavailableError on failure."""

    async def get_faq_answer(self, faq_id: str, user: UserContext, *, interaction_id: str) -> FaqAnswer | None:
        """None when the entry is unknown, expired or not for this user: search instead."""
