from __future__ import annotations

from typing import Protocol

from src.domains import CaseResult, GoldenCase


class ChatTargetPort(Protocol):
    """The deployed chatbot, called like a user would (offline evaluation)."""

    async def ask(self, case: GoldenCase) -> CaseResult:
        """Ask one golden case and record what happened. Errors go into CaseResult.error."""
