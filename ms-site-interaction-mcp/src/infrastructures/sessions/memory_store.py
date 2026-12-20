from __future__ import annotations

from typing import Any

from src.domains import BrowserSession, SessionLimits

from .codec import from_record, to_record


class InMemorySessionStore:
    """Implements SessionStorePort in this process: local runs with one task only. Lost on restart."""

    def __init__(self, *, limits: SessionLimits) -> None:
        self._records: dict[tuple[str, str], dict[str, Any]] = {}
        self._limits = limits

    async def get(self, owner: str, handle: str) -> BrowserSession | None:
        record = self._records.get((owner, handle))
        return from_record(record) if record else None

    async def list_for(self, owner: str) -> list[BrowserSession]:
        return [from_record(record) for (key_owner, _), record in self._records.items() if key_owner == owner]

    async def put(self, session: BrowserSession) -> None:
        # Through the codec, like the DynamoDB store, so both keep exactly the same fields.
        self._records[(session.owner, session.handle)] = to_record(session, limits=self._limits)

    async def delete(self, owner: str, handle: str) -> None:
        self._records.pop((owner, handle), None)
