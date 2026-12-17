from __future__ import annotations

from dataclasses import dataclass

from src.domains import UserContext


@dataclass(frozen=True)
class GetFaqAnswerRequest:
    faq_id: str
    user: UserContext


@dataclass(frozen=True)
class FaqAnswerDTO:
    faq_id: str
    question: str
    answer: str
    faq_version: str
