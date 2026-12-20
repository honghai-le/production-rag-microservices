"""What a knowledge lookup tells the planner: whether the knowledge base covers a search query.

The agent strategy lets the model check coverage before it decides (probe_knowledge). It sees a
verdict and document titles per query, never passage text. Code records the verdict on the decision
as a reason code, for audits and the golden set; the verdict never makes a question searchable that
the rules refuse or hand off.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from enum import StrEnum

from .models import Action, QueryDecision
from .text import normalize


class Coverage(StrEnum):
    ENOUGH = "enough"  # a passage reached ms-retriever's sufficiency threshold for the query
    PARTIAL = "partial"  # passages matched the query, none reached the threshold
    NONE = "none"  # no passage matched the query


@dataclass(frozen=True)
class KnowledgeProbe:
    query: str  # as searched by ms-retriever (trimmed, duplicates removed)
    coverage: Coverage
    best_score: float  # rerank score of the best passage, 0 to 1
    titles: tuple[str, ...] = ()  # titles of the best documents, for the model only


def coverage_of(*, sufficient: bool, matched_passages: int) -> Coverage:
    if sufficient:
        return Coverage.ENOUGH
    return Coverage.PARTIAL if matched_passages else Coverage.NONE


def clean_queries(queries: Iterable[str], *, limit: int) -> tuple[str, ...]:
    """Trimmed, non-empty, without duplicates (case and spacing ignored), at most limit."""
    unique: dict[str, str] = {}
    for query in queries:
        text = query.strip()
        if text:
            unique.setdefault(normalize(text), text)
    return tuple(unique.values())[:limit]


# Worst first: one query the knowledge base does not cover is what matters for the decision.
_WORST_FIRST = (Coverage.NONE, Coverage.PARTIAL, Coverage.ENOUGH)


def with_probe_reason(decision: QueryDecision, probes: Sequence[KnowledgeProbe]) -> QueryDecision:
    """A search decision with "probe.<coverage>" added when the model checked its queries, else unchanged.

    The worst coverage among the decision's probed queries is recorded. Queries the model did not
    probe, and every action other than search, are left alone.
    """
    if decision.action is not Action.SEARCH or not probes:
        return decision
    wanted = {normalize(query) for query in decision.search_queries}
    found = {probe.coverage for probe in probes if normalize(probe.query) in wanted}
    worst = next((coverage for coverage in _WORST_FIRST if coverage in found), None)
    if worst is None:
        return decision
    return replace(decision, reasons=(*decision.reasons, f"probe.{worst}"))
