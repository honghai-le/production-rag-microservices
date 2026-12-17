from __future__ import annotations

from src.applications.dtos import UnmaskRequest, UnmaskResponse
from src.applications.ports import TokenVaultPort


class UnmaskUseCase:
    """Restore only the tokens whose entity types this user is allowed to see."""

    def __init__(self, token_vault: TokenVaultPort) -> None:
        self._vault = token_vault

    async def execute(self, request: UnmaskRequest) -> UnmaskResponse:
        # TODO: replace complete tokens only (a sentence never ends inside a token), and only for
        # entity types in request.allowed_types; leave the other tokens as they are.
        raise NotImplementedError
