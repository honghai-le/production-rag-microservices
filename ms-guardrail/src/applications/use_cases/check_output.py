from __future__ import annotations

import asyncio

from src.applications.dtos import CheckOutputRequest, GuardResponse
from src.applications.errors import InvalidInputError
from src.applications.ports import ContentPolicyPort, PiiMaskerPort
from src.domains import Source, Verdict


class CheckOutputUseCase:
    """Every sentence a model writes, before it is sent."""

    def __init__(self, content_policy: ContentPolicyPort, pii_masker: PiiMaskerPort, *, max_chars: int) -> None:
        self._policy = content_policy
        self._masker = pii_masker
        self._max_chars = max_chars

    async def execute(self, request: CheckOutputRequest) -> GuardResponse:
        if len(request.text) > self._max_chars:
            raise InvalidInputError(f"Text must be at most {self._max_chars} characters.")

        # Both checks run at once: this call sits on the path of every streamed sentence.
        result, leaked = await asyncio.gather(
            self._policy.check(request.text, source=Source.OUTPUT),
            self._masker.find_entity_types(request.text),
        )
        reasons = result.reasons + tuple(f"PII_LEAK:{entity}" for entity in leaked)
        verdict = Verdict.BLOCKED if result.blocked or leaked else Verdict.ALLOWED
        return GuardResponse(verdict=verdict, reasons=reasons)
