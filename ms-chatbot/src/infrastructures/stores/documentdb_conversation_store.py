"""ConversationStorePort adapter on Amazon DocumentDB (MongoDB API, PyMongo's native async client).

Collection interactions: one document per question, _id = interaction id.
"""

from __future__ import annotations

from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any, Literal

from pymongo import ASCENDING, DESCENDING, AsyncMongoClient

from src.applications.dtos import ConversationTurnDTO
from src.applications.ports import AnswerRecord
from src.domains import Turn, UserContext


class DocumentDbConversationStore:
    def __init__(self, client: AsyncMongoClient[dict[str, Any]], *, database: str) -> None:
        self._interactions = client[database]["interactions"]

    async def ensure_indexes(self) -> None:
        await self._interactions.create_index([("conversation_id", ASCENDING), ("created_at", DESCENDING)])

    async def save_question(self, interaction_id: str, conversation_id: str, user: UserContext) -> None:
        await self._interactions.insert_one(
            {
                "_id": interaction_id,
                "conversation_id": conversation_id,
                "user_id": user.user_id,
                "tenant": user.tenant,
                "status": "received",
                "created_at": datetime.now(UTC),
            }
        )

    async def save_masked_question(self, interaction_id: str, masked: str) -> None:
        await self._interactions.update_one(
            {"_id": interaction_id}, {"$set": {"question_masked": masked, "status": "running"}}
        )

    async def save_answer(self, interaction_id: str, record: AnswerRecord) -> None:
        await self._interactions.update_one({"_id": interaction_id}, {"$set": {**asdict(record), "status": "answered"}})

    async def recent_turns(self, conversation_id: str, *, limit: int) -> list[Turn]:
        # TODO: last `limit` answered interactions -> user and assistant turns, oldest first, masked text only.
        raise NotImplementedError

    async def conversation_turns(self, conversation_id: str, *, user_id: str) -> list[ConversationTurnDTO]:
        # TODO: filter on conversation_id and user_id together, oldest first.
        raise NotImplementedError

    async def owner_of(self, interaction_id: str) -> str | None:
        document = await self._interactions.find_one({"_id": interaction_id}, {"user_id": 1})
        return str(document["user_id"]) if document else None

    async def request_cancel(self, interaction_id: str) -> None:
        await self._interactions.update_one({"_id": interaction_id}, {"$set": {"cancel_requested": True}})

    async def is_cancelled(self, interaction_id: str) -> bool:
        document = await self._interactions.find_one({"_id": interaction_id, "cancel_requested": True}, {"_id": 1})
        return document is not None

    async def save_feedback(self, interaction_id: str, *, rating: Literal["up", "down"], comment: str | None) -> None:
        feedback = {"rating": rating, "comment": comment, "at": datetime.now(UTC)}
        await self._interactions.update_one({"_id": interaction_id}, {"$set": {"feedback": feedback}})
