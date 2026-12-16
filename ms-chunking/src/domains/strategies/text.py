"""Text: within one section, pack sentences up to target_tokens with overlap. Never cut a sentence."""

from __future__ import annotations

from collections.abc import Callable

from ..models import ChunkingConfig, Section


def split_text(
    section: Section, config: ChunkingConfig, count_tokens: Callable[[str], int]
) -> list[tuple[str, int, int]]:
    """(text, page_start, page_end) pieces for the paragraph and list blocks of a section."""
    # TODO: sentences from paragraphs (keep list items with their lead-in paragraph);
    # greedy packing to target_tokens; repeat the last sentences up to overlap_tokens;
    # merge a last piece under min_tokens into the previous one; a single sentence over
    # target_tokens is split at clause boundaries as a last resort.
    raise NotImplementedError
