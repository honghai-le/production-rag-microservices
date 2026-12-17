"""ConversationStorePort adapter on Amazon DocumentDB (MongoDB API, PyMongo's native async client).

Collection interactions: one document per question, _id = interaction id.
Collection conversations: one document per conversation, _id = conversation id, with its routing state.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Any, Literal

from pymongo import ASCENDING, DESCENDING, AsyncMongoClient

from src.applications.dtos import ConversationTurnDTO
from src.applications.ports import AnswerRecord
from src.domains import ConversationState, Turn, UserContext


class DocumentDbConversationStore:
    def __init__(self, client: AsyncMongoClient[dict[str, Any]], *, database: str) -> None:
        self._interactions = client[database]["interactions"]
        self._conversations = client[database]["conversations"]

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

    async def save_checkpoint(self, interaction_id: str, stage: str, data: Mapping[str, Any]) -> None:
        checkpoint = {"data": dict(data), "at": datetime.now(UTC)}
        await self._interactions.update_one({"_id": interaction_id}, {"$set": {f"checkpoints.{stage}": checkpoint}})

    async def conversation_state(self, conversation_id: str) -> ConversationState:
        document = await self._conversations.find_one({"_id": conversation_id}, {"state": 1})
        if not document or "state" not in document:
            return ConversationState()
        state = document["state"]
        return ConversationState(
            case_open=bool(state.get("case_open", False)),
            clarifications_asked=int(state.get("clarifications_asked", 0)),
            refused_before=bool(state.get("refused_before", False)),
        )

    async def save_conversation_state(self, conversation_id: str, state: ConversationState) -> None:
        await self._conversations.update_one(
            {"_id": conversation_id},
            {"$set": {"state": asdict(state), "updated_at": datetime.now(UTC)}},
            upsert=True,
        )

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
