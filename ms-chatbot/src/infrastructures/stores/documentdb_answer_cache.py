"""AnswerCachePort adapter on Amazon DocumentDB. Verified answers only; a failure is a miss."""

from __future__ import annotations

from typing import Any

from pymongo import AsyncMongoClient

from src.domains import StreamEvent


class DocumentDbAnswerCache:
    def __init__(self, client: AsyncMongoClient[dict[str, Any]], *, database: str, ttl_seconds: int) -> None:
        self._collection = client[database]["answer_cache"]
        self._ttl_seconds = ttl_seconds

    async def ensure_indexes(self) -> None:
        await self._collection.create_index("created_at", expireAfterSeconds=self._ttl_seconds)

    async def get(self, key: str) -> list[StreamEvent] | None:
        # TODO: find by _id, rebuild StreamEvents; catch every PyMongoError and return None.
        raise NotImplementedError

    async def put(self, key: str, events: list[StreamEvent]) -> None:
        # TODO: upsert with the cited document ids, so ms-ingestion can clear entries citing a superseded
        # document; swallow errors.
        raise NotImplementedError
