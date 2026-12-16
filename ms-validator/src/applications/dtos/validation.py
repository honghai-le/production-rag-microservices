from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from src.domains import Passage, SentenceJudgement


@dataclass(frozen=True)
class CheckSentenceRequest:
    sentence: str
    passages: tuple[Passage, ...]


@dataclass(frozen=True)
class CheckSentenceResponse:
    ok: bool
    problems: tuple[str, ...] = ()


@dataclass(frozen=True)
class CheckAnswerRequest:
    interaction_id: str
    answer: str
    passages: tuple[Passage, ...]


@dataclass(frozen=True)
class CheckAnswerResponse:
    supported: bool
    sentences: tuple[SentenceJudgement, ...]
    judge_model: str


@dataclass(frozen=True)
class SubmitFeedbackRequest:
    interaction_id: str
    rating: Literal["up", "down"]
    comment: str | None = None
