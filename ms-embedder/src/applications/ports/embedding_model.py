from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from src.domains import Embedding, EmbeddingInput, InputType


class EmbeddingModelPort(Protocol):
    @property
    def model_id(self) -> str: ...

    @property
    def dimension(self) -> int: ...

    def embed(self, batch: Sequence[EmbeddingInput], input_type: InputType) -> list[Embedding]:
        """One embedding per input, same order. Raise EmbeddingModelError on failure."""
