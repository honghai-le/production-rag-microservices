from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from src.domains import LabeledQuery, Turn


class QueryTranslatorPort(Protocol):
    async def translate(
        self, message: str, history: Sequence[Turn], *, has_attachments: bool, interaction_id: str
    ) -> list[LabeledQuery]:
        """Standalone, labeled queries. Raise DependencyUnavailableError on failure."""
