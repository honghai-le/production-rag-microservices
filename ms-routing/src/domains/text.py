"""Phrase and quote matching on masked text: case-insensitive, whitespace-insensitive, whole words."""

from __future__ import annotations

import re
from collections.abc import Iterable

_SPACES = re.compile(r"\s+")


def normalize(text: str) -> str:
    return _SPACES.sub(" ", text).strip().casefold()


def find_phrase(text: str, phrases: Iterable[str]) -> str | None:
    """The first phrase that appears in text as whole words, or None."""
    normalized = normalize(text)
    for phrase in phrases:
        if re.search(rf"(?<!\w){re.escape(normalize(phrase))}(?!\w)", normalized):
            return phrase
    return None


def quote_in(text: str, quote: str) -> bool:
    """True when the quote appears in the text. An empty quote never does."""
    normalized_quote = normalize(quote)
    return bool(normalized_quote) and normalized_quote in normalize(text)
