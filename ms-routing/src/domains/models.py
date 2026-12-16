"""Entities of the routing service. No third-party imports."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Scenario(StrEnum):
    RAG = "rag"
    FIXED_ANSWER = "fixed_answer"
    CLARIFY = "clarify"
    CHITCHAT = "chitchat"
    REFUSE = "refuse"
    HANDOFF = "handoff"
    STOPPED = "stopped"  # emergency stop: a notice instead of an answer


@dataclass(frozen=True)
class UserContext:
    """From the verified token (ms-chatbot passes it on), never from a model."""

    user_id: str
    tenant: str
    roles: tuple[str, ...] = ()
    groups: tuple[str, ...] = ()


@dataclass(frozen=True)
class LabeledQuery:
    query: str
    label: str  # the translator's label as text; an unknown label routes to CLARIFY
    language: str | None = None


@dataclass(frozen=True)
class RoutingDecision:
    query: str
    label: str
    scenario: Scenario
    reason_code: str  # which rule decided, e.g. "label.knowledge_question"
    policy_version: str
    fixed_answer: str | None = None
