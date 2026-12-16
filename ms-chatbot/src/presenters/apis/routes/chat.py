"""Chat over REST + server-sent events. Event names and payloads are listed in the README."""

from __future__ import annotations

import json
import uuid
from collections.abc import AsyncIterator

from fastapi import APIRouter, Depends, Header, Query, status
from sse_starlette.sse import EventSourceResponse, ServerSentEvent

from src.applications.dtos import CancelChatRequest, ChatRequest, ReplayEventsRequest
from src.applications.use_cases import CancelChatUseCase, ChatUseCase, ReplayEventsUseCase
from src.configs.settings import Settings
from src.domains import StreamEvent, UserContext
from src.presenters.apis.dependencies import (
    get_cancel_chat_use_case,
    get_chat_use_case,
    get_current_user,
    get_replay_events_use_case,
    get_settings,
)
from src.presenters.apis.models import ChatRequestBody

router = APIRouter(prefix="/chat", tags=["chat"])

INTERACTION_ID_HEADER = "X-Interaction-ID"


async def _to_sse(events: AsyncIterator[StreamEvent]) -> AsyncIterator[ServerSentEvent]:
    async for event in events:
        # The id lets the browser's EventSource send Last-Event-ID when it reconnects.
        yield ServerSentEvent(id=str(event.seq), event=event.type.value, data=json.dumps(event.data))


@router.post("")
async def chat(
    payload: ChatRequestBody,
    user: UserContext = Depends(get_current_user),
    use_case: ChatUseCase = Depends(get_chat_use_case),
    settings: Settings = Depends(get_settings),
) -> EventSourceResponse:
    request = ChatRequest(
        interaction_id=f"it_{uuid.uuid4().hex}",
        conversation_id=payload.conversation_id or f"c_{uuid.uuid4().hex}",
        user=user,
        message=payload.message,
        attachment_ids=tuple(payload.attachment_ids),
    )
    # TODO: run the answer in a background task that writes to the event log, and only tail the log here,
    # so an answer is not lost when the client disconnects; it reconnects to GET /chat/{id}/events.
    return EventSourceResponse(
        _to_sse(use_case.execute(request)),
        ping=settings.SSE_PING_SECONDS,
        headers={INTERACTION_ID_HEADER: request.interaction_id},
    )


@router.get("/{interaction_id}/events")
async def replay_events(
    interaction_id: str,
    after: int = Query(default=0, ge=0, description="Last event id the client received."),
    last_event_id: str | None = Header(default=None, description="Sent by EventSource on reconnect; wins."),
    user: UserContext = Depends(get_current_user),
    use_case: ReplayEventsUseCase = Depends(get_replay_events_use_case),
    settings: Settings = Depends(get_settings),
) -> EventSourceResponse:
    start = int(last_event_id) if last_event_id and last_event_id.isdigit() else after
    events = await use_case.execute(ReplayEventsRequest(interaction_id=interaction_id, user=user, after=start))
    return EventSourceResponse(_to_sse(events), ping=settings.SSE_PING_SECONDS)


@router.post("/{interaction_id}/cancel", status_code=status.HTTP_202_ACCEPTED)
async def cancel_chat(
    interaction_id: str,
    user: UserContext = Depends(get_current_user),
    use_case: CancelChatUseCase = Depends(get_cancel_chat_use_case),
) -> None:
    await use_case.execute(CancelChatRequest(interaction_id=interaction_id, user=user))
