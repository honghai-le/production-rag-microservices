from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from src.domains import Action, Plan, ProposedSignal, QueryLabel


@dataclass(frozen=True)
class PlanningRequest:
    system_prompt: str  # same for every user until the scope, FAQ or policy changes: cached
    user_content: str


@dataclass(frozen=True)
class ProposedPart:
    """One simple question as the model split, labelled and decided it, before code checks it."""

    query: str
    label: QueryLabel
    topic: str  # checked against the scope by the use case
    faq_ref: str | None  # short id from the prompt (F003), mapped to the entry's UUID by the use case
    language: str | None
    action: Action
    reason: str
    signals: tuple[ProposedSignal, ...]
    plan: Plan
    search_queries: tuple[str, ...]


@dataclass(frozen=True)
class PlanningResult:
    parts: tuple[ProposedPart, ...]
    summary: str  # the model's summarized reasoning: logged with the interaction id, never returned


class PlannerPort(Protocol):
    @property
    def model_id(self) -> str: ...

    async def plan(self, request: PlanningRequest) -> PlanningResult:
        """Split, label and propose. Raise PlannerError when there is no usable answer."""
