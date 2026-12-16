from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from src.domains import Passage, SentenceJudgement


class JudgePort(Protocol):
    @property
    def model_id(self) -> str: ...

    async def judge_support(self, sentences: Sequence[str], passages: Sequence[Passage]) -> list[SentenceJudgement]:
        """One verdict per sentence. Raise JudgeUnavailableError when there is no usable verdict."""
