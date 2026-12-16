"""Reciprocal rank fusion (RRF): merge ranked lists without comparing their raw scores.

BM25 scores and cosine similarities live on different scales; RRF only uses ranks.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence


def reciprocal_rank_fusion(rankings: Sequence[Sequence[str]], *, k: int = 60) -> list[str]:
    """Return ids ordered by sum(1 / (k + rank)) over every list they appear in (rank starts at 1)."""
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        for rank, item_id in enumerate(ranking, start=1):
            scores[item_id] += 1.0 / (k + rank)
    return sorted(scores, key=scores.__getitem__, reverse=True)
