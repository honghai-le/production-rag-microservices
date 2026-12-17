from __future__ import annotations

from dataclasses import dataclass

from src.domains import OTHER_TOPIC, QueryLabel, ReasoningHint


@dataclass(frozen=True)
class TurnDTO:
    role: str  # "user" or "assistant"
    content: str  # masked


@dataclass(frozen=True)
class TranslateQueryRequest:
    interaction_id: str
    message: str  # already masked by ms-guardrail
    history: tuple[TurnDTO, ...] = ()
    has_attachments: bool = False


@dataclass(frozen=True)
class SimpleQueryDTO:
    query: str  # standalone: understandable without the conversation
    label: QueryLabel
    topic: str = OTHER_TOPIC  # a topic id of config/scope.yaml, or "other"
    needs_reasoning: bool = False  # ms-routing sends it to its reasoning tier
    reasoning_hints: tuple[ReasoningHint, ...] = ()
    faq_id: str | None = None  # UUID of the FAQ entry that answers the whole query
    faq_question: str | None = None  # that entry's question, never its answer
    language: str | None = None


@dataclass(frozen=True)
class TranslateQueryResponse:
    queries: tuple[SimpleQueryDTO, ...]
    model: str
    prompt_version: str
    scope_version: str
    faq_version: str
    fallback_used: bool = False
