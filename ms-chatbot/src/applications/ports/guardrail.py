from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class InputCheckResult:
    allowed: bool
    masked_text: str | None = None  # set when allowed
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True)
class OutputCheckResult:
    allowed: bool
    reasons: tuple[str, ...] = ()


class GuardrailPort(Protocol):
    """ms-guardrail. Every method raises GuardrailUnavailableError on failure: safety fails closed."""

    async def check_input(self, text: str, *, interaction_id: str) -> InputCheckResult:
        """Attack check on the raw text, then masking of personal data."""

    async def check_output(self, sentence: str, *, interaction_id: str) -> OutputCheckResult:
        """Policy check and personal-data leak check on one sentence before it is sent."""

    async def unmask(self, text: str, *, interaction_id: str, allowed_types: Sequence[str]) -> str:
        """Put back the values of the token types this user may see."""
