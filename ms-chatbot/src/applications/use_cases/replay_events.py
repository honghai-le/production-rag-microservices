from __future__ import annotations

from collections.abc import AsyncIterator

from src.applications.dtos import ReplayEventsRequest
from src.applications.errors import NotFoundError
from src.applications.ports import ConversationStorePort, EventLogPort
from src.domains import StreamEvent


class ReplayEventsUseCase:
    """Reconnect: the events after the last one the client received."""

    def __init__(self, conversation_store: ConversationStorePort, event_log: EventLogPort) -> None:
        self._store = conversation_store
        self._event_log = event_log

    async def execute(self, request: ReplayEventsRequest) -> AsyncIterator[StreamEvent]:
        # Checked before the stream starts, so a wrong id gets a 404 and not an empty 200 stream.
        if await self._store.owner_of(request.interaction_id) != request.user.user_id:
            raise NotFoundError("Interaction not found.")
        return self._events(request)

    async def _events(self, request: ReplayEventsRequest) -> AsyncIterator[StreamEvent]:
        for event in await self._event_log.events_after(request.interaction_id, request.after):
            yield event
        # TODO: while the answer is still running, follow new events until the done event.
