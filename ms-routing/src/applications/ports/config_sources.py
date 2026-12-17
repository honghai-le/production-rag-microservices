from __future__ import annotations

from typing import Protocol

from src.domains import Policy, Scope


class PolicySourcePort(Protocol):
    async def current(self) -> Policy | None:
        """The policy in force: the last good one if a reload failed, None if none was ever loaded."""


class ScopeSourcePort(Protocol):
    async def current(self) -> Scope | None:
        """The assistant scope in force (config/scope.yaml), same rules as the policy."""
