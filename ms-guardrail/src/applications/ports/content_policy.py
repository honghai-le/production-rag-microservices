from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from src.domains import Source


@dataclass(frozen=True)
class PolicyResult:
    blocked: bool
    reasons: tuple[str, ...] = ()  # e.g. "PROMPT_ATTACK", "DENIED_TOPIC:investment-advice"


class ContentPolicyPort(Protocol):
    async def check(self, text: str, *, source: Source) -> PolicyResult:
        """Prompt attacks, jailbreaks, denied topics, content filters. Raise PolicyCheckError on failure."""
