"""Decides which pages are good enough as parsed and which need OCR."""

from __future__ import annotations

from dataclasses import dataclass

from .models import PageStats


@dataclass(frozen=True)
class ConfidenceRules:
    min_chars_per_page: int
    max_bad_char_ratio: float
    max_image_area_ratio: float = 0.8


def page_confidence(stats: PageStats, rules: ConfidenceRules) -> float:
    """0 means "send to OCR"; 1 means "the text layer is clean"."""
    if stats.chars < rules.min_chars_per_page and stats.image_count > 0:
        return 0.0  # a scan
    if stats.image_area_ratio >= rules.max_image_area_ratio:
        return 0.0  # a scanned page inside a digital PDF
    if stats.chars and stats.bad_chars / stats.chars > rules.max_bad_char_ratio:
        return 0.0  # broken font encoding
    # TODO: a graded score (for example, penalize very short pages without images less).
    return 1.0


def pages_for_ocr(pages: list[PageStats], rules: ConfidenceRules) -> list[int]:
    return [p.page for p in pages if page_confidence(p, rules) == 0.0]
