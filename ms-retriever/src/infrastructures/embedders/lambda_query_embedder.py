"""QueryEmbedderPort adapter: invokes the ms-embedder Lambda directly (no HTTP hop), input_type search_query."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from src.applications.errors import DependencyUnavailableError


class LambdaQueryEmbedder:
    def __init__(self, function_name: str, *, region: str) -> None:
        config = Config(retries={"mode": "standard", "max_attempts": 3}, max_pool_connections=50)
        self._lambda = boto3.client("lambda", region_name=region, config=config)
        self._function_name = function_name

    async def embed_queries(self, queries: Sequence[str]) -> list[list[float]]:
        payload = json.dumps({"input_type": "search_query", "texts": list(queries)}).encode()
        try:
            # boto3 is synchronous: the call runs in a worker thread so the event loop keeps serving.
            body = await asyncio.to_thread(self._invoke, payload)
        except (BotoCoreError, ClientError) as exc:
            raise DependencyUnavailableError("ms-embedder invoke failed.", cause=exc) from exc
        vectors: list[list[float]] = body["vectors"]
        return vectors

    def _invoke(self, payload: bytes) -> dict[str, Any]:
        response = self._lambda.invoke(
            FunctionName=self._function_name, InvocationType="RequestResponse", Payload=payload
        )
        if "FunctionError" in response:
            raise DependencyUnavailableError("ms-embedder failed.", detail={"error": response["FunctionError"]})
        body: dict[str, Any] = json.loads(response["Payload"].read())
        return body
