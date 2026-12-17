from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from src.domains import Handoff


@dataclass(frozen=True)
class HandoffRequest:
    """One case per turn. handoff_id makes a retried publish safe: the case system drops duplicates."""

    handoff_id: str
    interaction_id: str
    conversation_id: str
    user_id: str
    tenant: str
    handoff: Handoff
    masked_message: str  # never the raw message


class CaseIntakePort(Protocol):
    async def request_handoff(self, request: HandoffRequest) -> None:
        """Raise DependencyUnavailableError when the request could not be recorded."""
