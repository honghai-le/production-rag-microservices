from __future__ import annotations

from src.applications.dtos import GuardResponse, ScanContentRequest
from src.applications.ports import ContentPolicyPort, PiiMaskerPort


class ScanContentUseCase:
    """Ingestion and chat attachments: hidden instructions and a personal-data report."""

    def __init__(self, content_policy: ContentPolicyPort, pii_masker: PiiMaskerPort, *, max_chars: int) -> None:
        self._policy = content_policy
        self._masker = pii_masker
        self._max_chars = max_chars

    async def execute(self, request: ScanContentRequest) -> GuardResponse:
        # TODO: scan in pieces of at most max_chars (the Bedrock Guardrails text limit), a few at a
        # time with asyncio.gather; blocked if any piece is; collect the PII types found.
        raise NotImplementedError
