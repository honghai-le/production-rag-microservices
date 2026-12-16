"""ReviewQueuePort adapter: Amazon SQS. A reviewer tool reads the queue (out of scope here)."""

from __future__ import annotations

import asyncio
import json

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from src.applications.errors import DependencyUnavailableError


class SqsReviewQueue:
    def __init__(self, queue_url: str, *, region: str) -> None:
        # boto3 is synchronous: calls run in a worker thread so the event loop keeps serving.
        self._sqs = boto3.client("sqs", region_name=region)
        self._queue_url = queue_url

    async def submit(self, interaction_id: str, *, reason: str) -> None:
        body = json.dumps({"interaction_id": interaction_id, "reason": reason})
        try:
            await asyncio.to_thread(self._sqs.send_message, QueueUrl=self._queue_url, MessageBody=body)
        except (BotoCoreError, ClientError) as exc:
            raise DependencyUnavailableError("Review queue is unavailable.", cause=exc) from exc
