from __future__ import annotations

from typing import Protocol


class MetricsSinkPort(Protocol):
    async def put(self, metrics: dict[str, float], *, properties: dict[str, str]) -> None:
        """Publish metrics; properties are searchable in the logs, not metric dimensions."""
