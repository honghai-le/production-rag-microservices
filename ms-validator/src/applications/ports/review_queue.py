from __future__ import annotations

from typing import Protocol


class ReviewQueuePort(Protocol):
    async def submit(self, interaction_id: str, *, reason: str) -> None:
        """Queue an interaction for human review."""
