"""TokenVaultPort adapter: one DocumentDB document per interaction, deleted by a TTL index."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from pymongo import AsyncMongoClient


class DocumentDbTokenVault:
    def __init__(self, client: AsyncMongoClient[dict[str, Any]], *, database: str, ttl_seconds: int) -> None:
        self._collection = client[database]["pii_tokens"]
        self._ttl_seconds = ttl_seconds

    async def ensure_indexes(self) -> None:
        # TTL index: DocumentDB deletes the values ttl_seconds after the first one was stored.
        await self._collection.create_index("created_at", expireAfterSeconds=self._ttl_seconds)

    async def put(self, interaction_id: str, values: dict[str, str]) -> None:
        await self._collection.update_one(
            {"_id": interaction_id},
            {
                "$set": {f"values.{token}": value for token, value in values.items()},
                "$setOnInsert": {"created_at": datetime.now(UTC)},
            },
            upsert=True,
        )

    async def get(self, interaction_id: str) -> dict[str, str]:
        document = await self._collection.find_one({"_id": interaction_id}) or {}
        values: dict[str, str] = document.get("values", {})
        return values
