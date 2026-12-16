"""Entities of the chat service. No third-party imports."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


@dataclass(frozen=True)
class UserContext:
    """From the verified token. The access filter is built from this, never from a model."""

    user_id: str
    tenant: str
    groups: tuple[str, ...] = ()
    roles: tuple[str, ...] = ()


@dataclass(frozen=True)
class Turn:
    role: str  # "user" or "assistant"
    content: str  # masked


@dataclass(frozen=True)
class LabeledQuery:
    query: str
    label: str  # a QueryLabel value of ms-query-translator, e.g. "knowledge_question"
    language: str | None = None


class Scenario(StrEnum):
    """Mirror of rag.routing.v1.Scenario."""

    RAG = "rag"
    FIXED_ANSWER = "fixed_answer"
    CLARIFY = "clarify"
    CHITCHAT = "chitchat"
    REFUSE = "refuse"
    HANDOFF = "handoff"
    STOPPED = "stopped"


@dataclass(frozen=True)
class RouteDecision:
    query: str
    label: str
    scenario: Scenario
    reason_code: str
    fixed_answer: str | None = None


@dataclass(frozen=True)
class Passage:
    """One chunk from the knowledge index, with everything a citation needs."""

    chunk_id: str
    document_id: str
    document_version: str
    title: str
    text: str
    page: int | None
    source_uri: str
    score: float = 0.0


@dataclass(frozen=True)
class Evidence:
    passages: tuple[Passage, ...]  # best first; the prompt numbers them S1, S2, ...
    sufficient: bool
    index_version: str


class EventType(StrEnum):
    """SSE event names. Payloads are listed in the README."""

    STATUS = "status"
    DELTA = "delta"
    CITATION = "citation"
    ANSWER = "answer"
    VERIFIED = "verified"
    RETRACT = "retract"
    ERROR = "error"
    DONE = "done"


@dataclass(frozen=True)
class StreamEvent:
    type: EventType
    data: dict[str, Any] = field(default_factory=dict)
    seq: int | None = None  # set once stored; the SSE id a client resumes from after a reconnect
