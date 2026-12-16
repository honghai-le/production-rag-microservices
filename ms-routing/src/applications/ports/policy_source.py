from __future__ import annotations

from typing import Protocol

from src.domains import Policy


class PolicySourcePort(Protocol):
    async def current(self) -> Policy | None:
        """The policy in force: the last good one if a reload failed, None if none was ever loaded."""
