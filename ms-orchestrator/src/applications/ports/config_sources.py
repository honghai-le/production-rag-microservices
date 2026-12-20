from __future__ import annotations

from typing import Protocol

from src.domains import FaqCatalog, FeatureFlags, Policy, Scope


class PolicySourcePort(Protocol):
    async def current(self) -> Policy | None:
        """The policy in force: the last good one if a reload failed, None if none was ever loaded."""


class ScopeSourcePort(Protocol):
    async def current(self) -> Scope | None:
        """The assistant scope in force (config/scope.yaml), same rules as the policy."""


class FaqSourcePort(Protocol):
    async def current(self) -> FaqCatalog | None:
        """The FAQ in force. A bundled file today, a database later: only the adapter changes."""


class FeatureFlagSourcePort(Protocol):
    async def current(self) -> FeatureFlags | None:
        """The flags in force (an AppConfig feature-flag profile), same rules as the policy.

        Unlike the policy, flags are optional: when they are missing or fail, the defaults apply.
        """
