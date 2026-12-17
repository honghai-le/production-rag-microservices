"""Entities of the chat service. No third-party imports."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


@dataclass(frozen=True)
class UserContext:
    """From the verified token. Access filters are built from this, never from a model."""

    user_id: str
    tenant: str
    groups: tuple[str, ...] = ()
    roles: tuple[str, ...] = ()


@dataclass(frozen=True)
class Turn:
    role: str  # "user" or "assistant"
    content: str  # masked


@dataclass(frozen=True)
class SimpleQuery:
    """One query from ms-query-translator. The labels are text: a new value never breaks this service."""

    question_id: str  # q1, q2, ... in the translator's order, set here
    query: str
    label: str  # e.g. "knowledge_question"
    topic: str  # a topic id of config/scope.yaml, or "other"
    needs_reasoning: bool = False
    reasoning_hints: tuple[str, ...] = ()
    faq_id: str | None = None
    faq_question: str | None = None  # never the answer
    language: str | None = None


@dataclass(frozen=True)
class ConversationState:
    """Kept per conversation and sent to ms-routing with every turn."""

    case_open: bool = False
    clarifications_asked: int = 0
    refused_before: bool = False


class Action(StrEnum):
    """Mirror of rag.routing.v1.Action: what this service does with a query."""

    SEARCH = "search"
    ANSWER_FAQ = "answer_faq"
    CLARIFY = "clarify"
    CHITCHAT = "chitchat"
    REFUSE = "refuse"
    HANDOFF = "handoff"
    STOPPED = "stopped"


class Plan(StrEnum):
    """Mirror of rag.routing.v1.Plan."""

    SINGLE_LOOKUP = "single_lookup"
    PARALLEL_LOOKUPS = "parallel_lookups"
    COMPARE = "compare"
    MULTI_HOP = "multi_hop"
    CHANGES_OVER_TIME = "changes_over_time"
    PROCEDURE = "procedure"
    NONE = "none"


@dataclass(frozen=True)
class Handoff:
    reasons: tuple[str, ...]
    priority: str  # normal, high or urgent
    queue: str


@dataclass(frozen=True)
class QueryDecision:
    question_id: str
    action: Action
    tier: str  # rules, reasoned or degraded: logged with the answer
    topic: str
    reasons: tuple[str, ...]
    plan: Plan = Plan.NONE
    search_queries: tuple[str, ...] = ()
    faq_id: str | None = None
    handoff: Handoff | None = None


@dataclass(frozen=True)
class TurnDecision:
    hold_answers: bool = False  # answer nothing: a person goes first
    handoff: Handoff | None = None  # one case for the whole turn


@dataclass(frozen=True)
class Passage:
    """One chunk from ms-retriever, with everything a citation needs."""

    chunk_id: str
    document_id: str
    document_version: str
    title: str
    text: str
    page: int | None
    source_uri: str
    score: float = 0.0
    matched_queries: tuple[int, ...] = ()


@dataclass(frozen=True)
class QueryCoverage:
    query: str
    best_score: float
    sufficient: bool


@dataclass(frozen=True)
class Evidence:
    passages: tuple[Passage, ...]  # the prompt numbers them S1, S2, ...
    coverage: tuple[QueryCoverage, ...]
    sufficient: bool  # every search query is covered
    index_version: str


@dataclass(frozen=True)
class FaqAnswer:
    faq_id: str
    question: str
    answer: str  # reviewed text, sent word for word
    faq_version: str


class EventType(StrEnum):
    """SSE event names. Payloads are listed in the README."""

    STATUS = "status"
    DELTA = "delta"
    CITATION = "citation"
    ANSWER = "answer"
    VERIFIED = "verified"
    RETRACT = "retract"
    HANDOFF = "handoff"
    ERROR = "error"
    DONE = "done"


@dataclass(frozen=True)
class StreamEvent:
    type: EventType
    data: dict[str, Any] = field(default_factory=dict)
    seq: int | None = None  # set once stored; the SSE id a client resumes from after a reconnect
