"""Deterministic sentence checks. Code only, so they can run on every sentence."""

from __future__ import annotations

import re
from collections.abc import Sequence

from .models import Passage, SentenceCheckResult

CITATION = re.compile(r"\[(S\d+)\]")
# Numbers with optional separators, decimals, percent and currency; dates like 2026-12-16 or 16/12/2026.
FIGURE = re.compile(r"\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{2,4}|(?:[$€£¥]\s?)?\d[\d,.]*\d%?|\d%?")


def check_sentence(sentence: str, passages: Sequence[Passage]) -> SentenceCheckResult:
    known = {p.passage_id: p for p in passages}
    cited = CITATION.findall(sentence)
    problems = [f"unknown_citation:{marker}" for marker in cited if marker not in known]

    cited_text = " ".join(known[m].text for m in cited if m in known)
    for figure in FIGURE.findall(CITATION.sub("", sentence)):
        # TODO: normalize before comparing (1,000 vs 1000, full-width digits, units).
        if figure not in cited_text:
            problems.append(f"figure_not_in_source:{figure}")

    return SentenceCheckResult(ok=not problems, problems=tuple(problems))
