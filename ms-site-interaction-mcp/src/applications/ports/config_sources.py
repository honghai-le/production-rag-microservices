from __future__ import annotations

from typing import Protocol

from src.domains import SitePolicy


class SitePolicySourcePort(Protocol):
    async def current(self) -> SitePolicy | None:
        """The site policy in force: the last good one if a reload failed, None if none was ever loaded."""


class HostResolverPort(Protocol):
    async def resolve(self, host: str) -> tuple[str, ...]:
        """The IP addresses the host resolves to. Empty when it does not resolve."""
