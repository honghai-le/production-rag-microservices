"""EventLogPort adapter on Amazon DocumentDB: every SSE event, numbered, for reconnects and replays."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pymongo import ASCENDING, AsyncMongoClient, ReturnDocument

from src.domains import EventType, StreamEvent


class DocumentDbEventLog:
    def __init__(self, client: AsyncMongoClient[dict[str, Any]], *, database: str, ttl_seconds: int = 86400) -> None:
        self._interactions = client[database]["interactions"]
        self._events = client[database]["events"]
        self._ttl_seconds = ttl_seconds  # replay is for reconnects; the answer itself is kept on the interaction

    async def ensure_indexes(self) -> None:
        await self._events.create_index([("interaction_id", ASCENDING), ("seq", ASCENDING)], unique=True)
        await self._events.create_index("created_at", expireAfterSeconds=self._ttl_seconds)

    async def append(self, interaction_id: str, event: StreamEvent) -> int:
        # The counter lives on the interaction, so sequence numbers have no gaps or duplicates.
        counter = await self._interactions.find_one_and_update(
            {"_id": interaction_id},
            {"$inc": {"event_seq": 1}},
            projection={"event_seq": 1},
            return_document=ReturnDocument.AFTER,
        )
        seq = int(counter["event_seq"]) if counter else 0
        await self._events.insert_one(
            {
                "interaction_id": interaction_id,
                "seq": seq,
                "type": event.type.value,
                "data": event.data,
                "created_at": datetime.now(UTC),
            }
        )
        return seq

    async def events_after(self, interaction_id: str, after: int) -> list[StreamEvent]:
        cursor = self._events.find({"interaction_id": interaction_id, "seq": {"$gt": after}}).sort("seq", ASCENDING)
        return [StreamEvent(EventType(d["type"]), d["data"], seq=d["seq"]) async for d in cursor]
