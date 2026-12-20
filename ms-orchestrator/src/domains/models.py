"""The orchestrator's vocabulary: ms-routing's, so both planning paths return the same decisions.

Values match protos/rag/routing/v1 (ACTION_SEARCH <-> Action.SEARCH), which
protos/rag/orchestrator/v1 imports.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Action(StrEnum):
    SEARCH = "search"
    ANSWER_FAQ = "answer_faq"
    CLARIFY = "clarify"
    CHITCHAT = "chitchat"
    REFUSE = "refuse"
    HANDOFF = "handoff"
    STOPPED = "stopped"  # set by the emergency stop only


class Tier(StrEnum):
    RULES = "rules"
    REASONED = "reasoned"
    DEGRADED = "degraded"


class Plan(StrEnum):
    SINGLE_LOOKUP = "single_lookup"
    PARALLEL_LOOKUPS = "parallel_lookups"
    COMPARE = "compare"
    MULTI_HOP = "multi_hop"
    CHANGES_OVER_TIME = "changes_over_time"
    PROCEDURE = "procedure"
    NONE = "none"  # not a search


class SignalType(StrEnum):
    PERSONAL_CASE = "personal_case"
    ADVICE_REQUEST = "advice_request"
    COMPLAINT = "complaint"
    INCIDENT = "incident"
    LEGAL_RISK = "legal_risk"
    HUMAN_REQUESTED = "human_requested"
    VULNERABILITY = "vulnerability"
    MISSING_DETAIL = "missing_detail"


class Strength(StrEnum):
    WEAK = "weak"
    STRONG = "strong"


class Priority(StrEnum):
    NORMAL = "normal"
    HIGH = "high"
    URGENT = "urgent"


PRIORITY_ORDER = (Priority.NORMAL, Priority.HIGH, Priority.URGENT)


@dataclass(frozen=True)
class UserContext:
    user_id: str
    tenant: str
    roles: tuple[str, ...] = ()
    groups: tuple[str, ...] = ()


@dataclass(frozen=True)
class Turn:
    role: str
    content: str  # masked


@dataclass(frozen=True)
class ConversationState:
    case_open: bool = False
    clarifications_asked: int = 0
    refused_before: bool = False


@dataclass(frozen=True)
class Query:
    """One simple question of the message, as the model split and labelled it, checked by code.

    Label and topic are plain text, as in ms-routing, so the policy's rules apply unchanged. The
    orchestrator never sets needs_reasoning or hints: the same model call already reasoned.
    """

    question_id: str
    query: str
    label: str
    topic: str
    needs_reasoning: bool = False
    reasoning_hints: tuple[str, ...] = ()
    faq_id: str | None = None
    faq_question: str | None = None
    language: str | None = None


@dataclass(frozen=True)
class Signal:
    type: SignalType
    strength: Strength
    quote: str
    quote_verified: bool


@dataclass(frozen=True)
class Handoff:
    reasons: tuple[str, ...]
    priority: Priority
    queue: str


@dataclass(frozen=True)
class QueryDecision:
    question_id: str
    action: Action
    tier: Tier
    topic: str
    reasons: tuple[str, ...]
    signals: tuple[Signal, ...] = ()
    plan: Plan = Plan.NONE
    search_queries: tuple[str, ...] = ()
    faq_id: str | None = None
    handoff: Handoff | None = None


@dataclass(frozen=True)
class TurnDecision:
    hold_answers: bool = False
    handoff: Handoff | None = None


@dataclass(frozen=True)
class PlannedPart:
    """One simple question and what to do with it."""

    question: Query
    decision: QueryDecision
