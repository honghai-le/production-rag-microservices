from __future__ import annotations

from typing import Protocol

from src.domains import FaqCatalog, Scope


class ScopeSourcePort(Protocol):
    async def current(self) -> Scope | None:
        """The scope in force: the last good one if a reload failed, None if none was ever loaded."""


class FaqSourcePort(Protocol):
    async def current(self) -> FaqCatalog | None:
        """The FAQ in force. A bundled file today, a database later: only the adapter changes."""
