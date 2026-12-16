"""Turns the Markdown that Claude writes for a page into canonical-document blocks."""

from __future__ import annotations

from typing import Any


def markdown_to_blocks(markdown: str, *, page: int, first_block_number: int) -> list[dict[str, Any]]:
    # TODO: headings (#) -> heading with level; tables (| ... |) -> table with rows and header_rows;
    # "> Figure:" lines -> figure with description; everything else -> paragraph or list_item.
    # Keep section_path from the headings seen so far.
    raise NotImplementedError
