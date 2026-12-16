"""ContentPolicyPort adapter: Amazon Bedrock Guardrails through the ApplyGuardrail API."""

from __future__ import annotations

import asyncio
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from src.applications.errors import PolicyCheckError
from src.applications.ports import PolicyResult
from src.domains import Source


class BedrockGuardrailsPolicy:
    def __init__(self, *, region: str, guardrail_id: str, guardrail_version: str) -> None:
        # boto3 is synchronous: each call runs in a worker thread, so the event loop keeps serving.
        config = Config(retries={"mode": "adaptive", "max_attempts": 3}, max_pool_connections=50)
        self._client = boto3.client("bedrock-runtime", region_name=region, config=config)
        self._guardrail_id = guardrail_id
        self._guardrail_version = guardrail_version

    async def check(self, text: str, *, source: Source) -> PolicyResult:
        try:
            response = await asyncio.to_thread(self._apply, text, source)
        except (BotoCoreError, ClientError) as exc:
            raise PolicyCheckError("Bedrock Guardrails call failed.", cause=exc) from exc

        blocked = response["action"] == "GUARDRAIL_INTERVENED"
        # TODO: read the policy names that fired from response["assessments"] into reasons.
        return PolicyResult(blocked=blocked, reasons=("GUARDRAIL_INTERVENED",) if blocked else ())

    def _apply(self, text: str, source: Source) -> dict[str, Any]:
        response: dict[str, Any] = self._client.apply_guardrail(
            guardrailIdentifier=self._guardrail_id,
            guardrailVersion=self._guardrail_version,
            source=source.value,
            content=[{"text": {"text": text}}],
        )
        return response
