from __future__ import annotations

import asyncio
from typing import Any

import boto3
from boto3.dynamodb.conditions import Key
from botocore.exceptions import BotoCoreError, ClientError

from src.applications.errors import DependencyUnavailableError
from src.domains import BrowserSession, SessionLimits

from .codec import from_record, to_record


class DynamoDbSessionStore:
    """Implements SessionStorePort with one DynamoDB table: partition key owner, sort key handle, TTL ttl.

    Any task behind the load balancer can serve any call, because the session lives here and not in
    the task. Reads are strongly consistent, so a call sees the refs the previous call saved.
    """

    def __init__(self, *, table_name: str, region: str, limits: SessionLimits) -> None:
        self._table = boto3.resource("dynamodb", region_name=region).Table(table_name)
        self._limits = limits

    async def get(self, owner: str, handle: str) -> BrowserSession | None:
        key = {"owner": owner, "handle": handle}
        item = await self._run(lambda: self._table.get_item(Key=key, ConsistentRead=True))
        record = item.get("Item")
        return from_record(record) if record else None

    async def list_for(self, owner: str) -> list[BrowserSession]:
        response = await self._run(
            lambda: self._table.query(KeyConditionExpression=Key("owner").eq(owner), ConsistentRead=True)
        )
        return [from_record(record) for record in response.get("Items", [])]

    async def put(self, session: BrowserSession) -> None:
        record = to_record(session, limits=self._limits)
        await self._run(lambda: self._table.put_item(Item=record))

    async def delete(self, owner: str, handle: str) -> None:
        await self._run(lambda: self._table.delete_item(Key={"owner": owner, "handle": handle}))

    @staticmethod
    async def _run(operation: Any) -> Any:
        try:
            return await asyncio.to_thread(operation)
        except (BotoCoreError, ClientError) as exc:
            raise DependencyUnavailableError("The session registry is not reachable. Try again.", cause=exc) from exc
