"""RerankerPort adapter: Cohere Rerank 3.5 on Amazon Bedrock."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Sequence
from dataclasses import replace
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from src.applications.errors import ModelProviderError
from src.domains import Passage


class CohereReranker:
    def __init__(self, model_id: str, *, region: str) -> None:
        config = Config(retries={"mode": "adaptive", "max_attempts": 3}, max_pool_connections=50)
        self._client = boto3.client("bedrock-runtime", region_name=region, config=config)
        self._model_id = model_id

    async def rerank(self, query: str, passages: Sequence[Passage], *, top_n: int) -> list[Passage]:
        if not passages:
            return []
        # TODO: check the request and response shape against the Bedrock docs for Cohere Rerank 3.5.
        body = {"query": query, "documents": [p.text for p in passages], "top_n": top_n, "api_version": 2}
        try:
            results = await asyncio.to_thread(self._invoke, body)
        except (BotoCoreError, ClientError) as exc:
            raise ModelProviderError("Rerank call failed.", cause=exc) from exc
        return [replace(passages[r["index"]], score=r["relevance_score"]) for r in results]

    def _invoke(self, body: dict[str, Any]) -> list[dict[str, Any]]:
        response = self._client.invoke_model(modelId=self._model_id, body=json.dumps(body))
        results: list[dict[str, Any]] = json.loads(response["body"].read())["results"]
        return results
