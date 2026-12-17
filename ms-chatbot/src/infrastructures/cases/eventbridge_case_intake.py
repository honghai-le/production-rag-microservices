"""CaseIntakePort adapter: one "HandoffRequested" event on Amazon EventBridge.

The case system (outside this repo) subscribes with a rule on source and detail type, creates or
updates the case, and drops a repeated handoff_id. Only masked text leaves this service.
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import asdict
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from src.applications.errors import DependencyUnavailableError
from src.applications.ports import HandoffRequest

SOURCE = "rag.chatbot"
DETAIL_TYPE = "HandoffRequested"


class EventBridgeCaseIntake:
    def __init__(self, bus_name: str, *, region: str) -> None:
        self._events = boto3.client("events", region_name=region)
        self._bus_name = bus_name

    async def request_handoff(self, request: HandoffRequest) -> None:
        detail: dict[str, Any] = asdict(request)
        entry = {
            "Source": SOURCE,
            "DetailType": DETAIL_TYPE,
            "Detail": json.dumps(detail),
            "EventBusName": self._bus_name,
        }
        try:
            response = await asyncio.to_thread(self._events.put_events, Entries=[entry])
        except (BotoCoreError, ClientError) as exc:
            raise DependencyUnavailableError("Handoff request was not published.", cause=exc) from exc
        if response["FailedEntryCount"]:
            raise DependencyUnavailableError("Handoff request was not published.", detail=response["Entries"])
