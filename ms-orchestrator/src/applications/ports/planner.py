from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from src.domains import Action, KnowledgeProbe, Plan, ProposedSignal, QueryLabel


class PlanningTools(Protocol):
    """What the planner may look up before it submits, already bound to the user of the turn."""

    async def probe_knowledge(self, queries: Sequence[str]) -> tuple[KnowledgeProbe, ...]:
        """Coverage of each query. Raise an ApplicationError when the lookup is refused or fails."""


@dataclass(frozen=True)
class PlanningRequest:
    system_prompt: str  # same for every user until the scope, FAQ or policy changes: cached
    user_content: str
    tools: PlanningTools | None = None  # None: the planner plans from the prompt alone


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
    probes: tuple[KnowledgeProbe, ...] = ()  # every lookup the model made, in order
    model_calls: int = 1


class PlannerPort(Protocol):
    @property
    def model_id(self) -> str: ...

    @property
    def lookup_rounds(self) -> int:
        """Replies in which the planner may use request.tools before it submits. 0: it never does."""

    async def plan(self, request: PlanningRequest) -> PlanningResult:
        """Split, label and propose, using request.tools when the planner can.

        Raise PlannerError when there is no usable answer.
        """
