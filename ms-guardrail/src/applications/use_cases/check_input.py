from __future__ import annotations

from src.applications.dtos import CheckInputRequest, GuardResponse
from src.applications.errors import ApplicationError, InvalidInputError, MaskingError
from src.applications.ports import ContentPolicyPort, PiiMaskerPort, TokenVaultPort
from src.domains import Source, Verdict


class CheckInputUseCase:
    """First step of serving: attack check on the raw text, then masking. Fails closed."""

    def __init__(
        self,
        content_policy: ContentPolicyPort,
        pii_masker: PiiMaskerPort,
        token_vault: TokenVaultPort,
        *,
        max_chars: int,
    ) -> None:
        self._policy = content_policy
        self._masker = pii_masker
        self._vault = token_vault
        self._max_chars = max_chars

    async def execute(self, request: CheckInputRequest) -> GuardResponse:
        if not request.text.strip() or len(request.text) > self._max_chars:
            raise InvalidInputError(f"Text must be 1 to {self._max_chars} characters.")

        result = await self._policy.check(request.text, source=Source.INPUT)
        if result.blocked:
            return GuardResponse(verdict=Verdict.BLOCKED, reasons=result.reasons)

        try:
            known = {value: token for token, value in (await self._vault.get(request.interaction_id)).items()}
            masked = await self._masker.mask(request.text, known_tokens=known)
            new_values = {e.token: e.value for e in masked.entities if e.value not in known}
            if new_values:
                await self._vault.put(request.interaction_id, new_values)
        except ApplicationError:
            raise
        except Exception as exc:  # pragma: no cover - defensive boundary protection
            raise MaskingError("Masking failed.", cause=exc) from exc
        return GuardResponse(verdict=Verdict.ALLOWED, masked_text=masked.text)
