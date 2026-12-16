from __future__ import annotations

from typing import Protocol


class TokenCounterPort(Protocol):
    def count(self, text: str) -> int:
        """Tokens of the embedding model, or a consistent estimate of them."""
