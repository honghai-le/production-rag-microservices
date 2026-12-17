from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal, Protocol

from src.domains import Passage


@dataclass(frozen=True)
class SentenceCheckResult:
    ok: bool
    problems: tuple[str, ...] = ()


@dataclass(frozen=True)
class AnswerCheckResult:
    supported: bool
    reason: str | None = None


class ValidatorPort(Protocol):
    async def check_sentence(self, sentence: str, passages: Sequence[Passage]) -> SentenceCheckResult:
        """Each citation refers to a supplied passage, and every number, date or amount is found in it."""

    async def check_answer(
        self, answer: str, passages: Sequence[Passage], *, interaction_id: str
    ) -> AnswerCheckResult:
        """Support check over the whole answer (judge model)."""

    async def submit_feedback(
        self, interaction_id: str, *, rating: Literal["up", "down"], comment: str | None
    ) -> None: ...
