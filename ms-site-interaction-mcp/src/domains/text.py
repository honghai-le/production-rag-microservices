"""Phrase matching on accessible names: case-insensitive, whitespace-insensitive, whole words."""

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


def clip(text: str, max_chars: int) -> tuple[str, bool]:
    """The text cut to max_chars at a line break where possible, and whether it was cut."""
    if len(text) <= max_chars:
        return text, False
    cut = text.rfind("\n", 0, max_chars)
    return text[: cut if cut > max_chars // 2 else max_chars], True
