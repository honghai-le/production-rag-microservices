from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from src.domains import QueryLabel, ReasoningHint


@dataclass(frozen=True)
class ConversationTurn:
    role: str
    content: str


@dataclass(frozen=True)
class TranslationModelRequest:
    system_prompt: str
    message: str
    topic_ids: tuple[str, ...]  # allowed values of the tool's topic field
    faq_refs: tuple[str, ...]  # allowed FAQ short ids (F001, ...); the tool also allows "" for none
    history: tuple[ConversationTurn, ...] = ()
    has_attachments: bool = False


@dataclass(frozen=True)
class LabeledQuery:
    query: str
    label: QueryLabel
    topic: str
    needs_reasoning: bool
    reasoning_hints: tuple[ReasoningHint, ...] = ()
    faq_ref: str | None = None  # short id from the prompt, mapped to the entry's UUID by the use case
    language: str | None = None


@dataclass(frozen=True)
class TranslationModelResponse:
    queries: tuple[LabeledQuery, ...]
    model: str


class TranslationModelPort(Protocol):
    @property
    def model_id(self) -> str: ...

    async def translate(self, request: TranslationModelRequest) -> TranslationModelResponse:
        """Split and label the message. Raise TranslationModelError when there is no usable answer."""
