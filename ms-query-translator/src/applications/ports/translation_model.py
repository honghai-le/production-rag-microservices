from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from src.domains import QueryLabel


@dataclass(frozen=True)
class ConversationTurn:
    role: str
    content: str


@dataclass(frozen=True)
class TranslationModelRequest:
    system_prompt: str
    message: str
    history: tuple[ConversationTurn, ...] = ()
    has_attachments: bool = False


@dataclass(frozen=True)
class LabeledQuery:
    query: str
    label: QueryLabel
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
