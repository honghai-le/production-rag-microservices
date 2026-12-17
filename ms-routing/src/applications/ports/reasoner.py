from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from src.domains import Proposal


@dataclass(frozen=True)
class ReasoningRequest:
    system_prompt: str  # same for every user until the scope changes: cached
    user_content: str


@dataclass(frozen=True)
class ReasoningResult:
    proposals: tuple[Proposal, ...]
    summary: str  # the model's summarized reasoning: logged with the interaction id, never returned


class ReasonerPort(Protocol):
    @property
    def model_id(self) -> str: ...

    async def reason(self, request: ReasoningRequest) -> ReasoningResult:
        """Propose a decision per query. Raise ReasonerError when there is no usable answer."""
