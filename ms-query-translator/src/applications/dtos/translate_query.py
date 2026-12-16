from __future__ import annotations

from dataclasses import dataclass

from src.domains import QueryLabel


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
    language: str | None = None


@dataclass(frozen=True)
class TranslateQueryResponse:
    queries: tuple[SimpleQueryDTO, ...]
    model: str
    prompt_version: str
    fallback_used: bool = False
