"""Merge the reranked passages of several queries into one list."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace

from .models import Passage


def merge_ranked(rankings: Sequence[Sequence[Passage]], *, top_n: int) -> tuple[Passage, ...]:
    """The best passage of each query in turn, then the second best of each, and so on, up to top_n.

    Sorting by score instead would let one query fill every slot: for "is Pro cheaper than Team?"
    the answer needs the Pro price and the Team price, not five passages about Pro. A passage found
    for several queries appears once, with its best score and every query it matched.
    """
    chosen: dict[str, Passage] = {}
    for rank in range(max((len(ranking) for ranking in rankings), default=0)):
        for query_index, ranking in enumerate(rankings):
            if rank >= len(ranking):
                continue
            passage = ranking[rank]
            seen = chosen.get(passage.chunk_id)
            if seen is not None:
                chosen[passage.chunk_id] = replace(
                    seen,
                    score=max(seen.score, passage.score),
                    matched_queries=tuple(sorted({*seen.matched_queries, query_index})),
                )
            elif len(chosen) < top_n:
                chosen[passage.chunk_id] = replace(passage, matched_queries=(query_index,))
    return tuple(chosen.values())
