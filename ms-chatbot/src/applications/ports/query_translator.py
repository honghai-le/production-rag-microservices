from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from src.domains import SimpleQuery, Turn


@dataclass(frozen=True)
class Translation:
    queries: tuple[SimpleQuery, ...]  # question ids q1, q2, ... already set
    model: str
    prompt_version: str
    scope_version: str
    faq_version: str
    fallback_used: bool = False


class QueryTranslatorPort(Protocol):
    async def translate(
        self, message: str, history: Sequence[Turn], *, has_attachments: bool, interaction_id: str
    ) -> Translation:
        """Standalone, labeled queries. Raise DependencyUnavailableError on failure."""
