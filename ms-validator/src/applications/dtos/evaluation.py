from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class RunGoldenSetRequest:
    release: str  # e.g. the Git commit SHA, to compare with the last release


@dataclass(frozen=True)
class RunGoldenSetResponse:
    metrics: dict[str, float]
    failed_gates: list[str] = field(default_factory=list)  # empty: the release may go ahead
