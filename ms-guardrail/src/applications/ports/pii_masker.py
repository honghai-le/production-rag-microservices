from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class PiiEntity:
    entity_type: str  # Presidio type, e.g. PERSON, CREDIT_CARD
    token: str  # what replaced the value, e.g. <PERSON_1>
    value: str  # the original text; stored in the vault only, never logged


@dataclass(frozen=True)
class MaskedText:
    text: str
    entities: tuple[PiiEntity, ...] = ()


class PiiMaskerPort(Protocol):
    async def mask(self, text: str, *, known_tokens: dict[str, str]) -> MaskedText:
        """Replace personal data with numbered tokens. known_tokens maps values already seen in this
        interaction to their token, so the same value always gets the same token."""

    async def find_entity_types(self, text: str) -> tuple[str, ...]:
        """Entity types of personal data present in text (unmasked leaks, scan reports)."""
