from __future__ import annotations

from typing import Protocol


class TokenVaultPort(Protocol):
    async def put(self, interaction_id: str, values: dict[str, str]) -> None:
        """Store {token: value} for one interaction; values expire with a TTL."""

    async def get(self, interaction_id: str) -> dict[str, str]:
        """{token: value} for one interaction; empty when expired or unknown."""
