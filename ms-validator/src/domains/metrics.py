"""Retrieval and gate metrics. Pure functions over case results."""

from __future__ import annotations

from collections.abc import Sequence


def recall_at_k(expected: Sequence[str], retrieved: Sequence[str], k: int) -> float:
    """Share of expected documents found in the top k."""
    if not expected:
        return 1.0
    top = set(retrieved[:k])
    return sum(1 for doc in expected if doc in top) / len(expected)


def reciprocal_rank(expected: Sequence[str], retrieved: Sequence[str]) -> float:
    """1 / rank of the first expected document, 0 if none was retrieved. MRR is its mean."""
    for rank, doc in enumerate(retrieved, start=1):
        if doc in expected:
            return 1.0 / rank
    return 0.0


def percentile(values: Sequence[float], p: float) -> float:
    """Nearest-rank percentile; enough for latency gates."""
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, round(p / 100 * (len(ordered) - 1)))
    return ordered[index]
