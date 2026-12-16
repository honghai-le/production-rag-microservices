from __future__ import annotations

import asyncio
from collections.abc import Sequence

from src.applications.dtos import RunGoldenSetRequest, RunGoldenSetResponse
from src.applications.ports import ChatTargetPort, Gates, GoldenSetPort, MetricsSinkPort
from src.domains import CaseResult, GoldenCase


class RunGoldenSetUseCase:
    """Ask every golden case, compute the metrics, compare them with the gates and the last release."""

    def __init__(
        self,
        golden_set: GoldenSetPort,
        chat_target: ChatTargetPort,
        metrics_sink: MetricsSinkPort,
        *,
        concurrency: int = 4,
    ) -> None:
        self._golden_set = golden_set
        self._target = chat_target
        self._metrics = metrics_sink
        self._concurrency = concurrency

    async def execute(self, request: RunGoldenSetRequest) -> RunGoldenSetResponse:
        cases = await self._golden_set.load_cases()
        gates = await self._golden_set.load_gates()
        semaphore = asyncio.Semaphore(self._concurrency)  # a few at a time: the target is a real deployment

        async def ask(case: GoldenCase) -> CaseResult:
            async with semaphore:
                return await self._target.ask(case)

        results = await asyncio.gather(*(ask(case) for case in cases))
        metrics = compute_metrics(cases, results)
        failed = failed_gates(metrics, gates, await self._golden_set.last_release_metrics())
        await self._metrics.put(metrics, properties={"release": request.release})
        return RunGoldenSetResponse(metrics=metrics, failed_gates=failed)


def compute_metrics(cases: Sequence[GoldenCase], results: Sequence[CaseResult]) -> dict[str, float]:
    """Keys match golden/gates.yaml, e.g. "retrieval.recall_at_8", "operations.p95_latency_ms"."""
    # TODO: one function per area (retrieval, answer, routing, safety, operations), using src.domains metrics.
    raise NotImplementedError


def failed_gates(metrics: dict[str, float], gates: Gates, last_release: dict[str, float] | None) -> list[str]:
    failed = [name for name, low in gates.minimums.items() if metrics.get(name, 0.0) < low]
    failed += [name for name, high in gates.maximums.items() if metrics.get(name, float("inf")) > high]
    # TODO: with last_release, also fail metrics that dropped by more than gates.max_regression.
    return failed
