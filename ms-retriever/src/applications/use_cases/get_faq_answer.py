"""Use case: the approved answer of one FAQ entry, for a user allowed to see it today."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date

from src.applications.dtos import FaqAnswerDTO, GetFaqAnswerRequest
from src.applications.errors import FaqNotFoundError, InvalidInputError
from src.applications.ports import FaqStorePort


class GetFaqAnswerUseCase:
    def __init__(self, faq_store: FaqStorePort, *, today: Callable[[], date] = date.today) -> None:
        self._faq_store = faq_store
        self._today = today

    async def execute(self, request: GetFaqAnswerRequest) -> FaqAnswerDTO:
        if not request.faq_id:
            raise InvalidInputError("faq_id is required.")
        stored = await self._faq_store.find(request.faq_id)
        if stored is None or not stored.entry.visible_to(request.user, self._today()):
            raise FaqNotFoundError("No FAQ answer for this id.")
        entry = stored.entry
        return FaqAnswerDTO(
            faq_id=entry.entry_id, question=entry.question, answer=entry.answer, faq_version=stored.catalog_version
        )
