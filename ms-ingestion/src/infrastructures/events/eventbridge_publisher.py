"""EventPublisherPort adapter: Amazon EventBridge."""

from __future__ import annotations

import json
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from src.applications.errors import DependencyUnavailableError

SOURCE = "rag.ingestion"


class EventBridgePublisher:
    def __init__(self, bus_name: str, *, region: str) -> None:
        self._events = boto3.client("events", region_name=region)
        self._bus_name = bus_name

    def publish(self, detail_type: str, detail: dict[str, Any]) -> None:
        entry = {
            "Source": SOURCE,
            "DetailType": detail_type,
            "Detail": json.dumps(detail),
            "EventBusName": self._bus_name,
        }
        try:
            response = self._events.put_events(Entries=[entry])
        except (BotoCoreError, ClientError) as exc:
            raise DependencyUnavailableError(f"Event {detail_type} was not published.", cause=exc) from exc
        if response["FailedEntryCount"]:
            raise DependencyUnavailableError(f"Event {detail_type} was not published.", detail=response["Entries"])
