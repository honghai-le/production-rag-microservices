from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from typing import Protocol

from src.domains import Passage, Turn


class AnswerModelPort(Protocol):
    @property
    def model_id(self) -> str: ...

    def stream_answer(
        self,
        question: str,
        passages: Sequence[Passage],
        history: Sequence[Turn],
        *,
        not_found: Sequence[str] = (),
    ) -> AsyncIterator[str]:
        """Yield text chunks. Raise AnswerRefusedError when the model declines, ModelProviderError on failure.

        not_found: search queries ms-retriever found no good passage for. The answer says so instead
        of filling the gap.
        """
        ...
