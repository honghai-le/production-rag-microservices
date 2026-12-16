from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from src.domains import GoldenCase


@dataclass(frozen=True)
class Gates:
    minimums: dict[str, float] = field(default_factory=dict)  # fail below
    maximums: dict[str, float] = field(default_factory=dict)  # fail above
    max_regression: float = 0.02  # fail when a metric drops more than this versus the last release


class GoldenSetPort(Protocol):
    async def load_cases(self) -> list[GoldenCase]: ...

    async def load_gates(self) -> Gates: ...

    async def last_release_metrics(self) -> dict[str, float] | None:
        """Metrics of the last release that passed, or None for the first run."""
