from __future__ import annotations

from typing import Protocol

from src.domains import BrowserSession


class SessionStorePort(Protocol):
    """The session registry: one record per open browser, under its owner.

    Every lookup is by (owner, handle), with the owner taken from the verified token, so a handle of
    another user is simply not found. Records expire by TTL at the session's absolute cap.
    """

    async def get(self, owner: str, handle: str) -> BrowserSession | None: ...

    async def list_for(self, owner: str) -> list[BrowserSession]: ...

    async def put(self, session: BrowserSession) -> None: ...

    async def delete(self, owner: str, handle: str) -> None: ...
