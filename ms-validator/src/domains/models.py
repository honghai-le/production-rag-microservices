"""Entities of the validator. No third-party imports."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


@dataclass(frozen=True)
class Passage:
    passage_id: str  # "S1", "S2", ... as numbered in the answer prompt
    text: str


class SentenceVerdict(StrEnum):
    SUPPORTED = "supported"
    PARTIALLY_SUPPORTED = "partially_supported"
    NOT_SUPPORTED = "not_supported"
    NO_CLAIM = "no_claim"  # a greeting or a transition: nothing to support


@dataclass(frozen=True)
class SentenceJudgement:
    index: int
    verdict: SentenceVerdict
    passage_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class SentenceCheckResult:
    ok: bool
    problems: tuple[str, ...] = ()  # e.g. "unknown_citation:S9", "figure_not_in_source:42%"


@dataclass(frozen=True)
class GoldenCase:
    """One line of golden/golden_set.jsonl."""

    case_id: str
    question: str
    user: dict[str, Any]
    expect: dict[str, Any]  # scenario, documents, documents_absent, must_contain
    history: tuple[dict[str, str], ...] = ()


@dataclass
class CaseResult:
    case_id: str
    scenario: str | None = None
    retrieved_documents: list[str] = field(default_factory=list)
    answer: str = ""
    verified: bool | None = None
    latency_ms: float = 0.0
    first_token_ms: float | None = None
    error: str | None = None
