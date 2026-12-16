"""Tables and sheets: never cut a row; big tables become row groups that repeat the header."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ..models import ChunkingConfig


def to_markdown(rows: list[list[str]], header_rows: int) -> str:
    if not rows:
        return ""
    header = rows[:header_rows] or rows[:1]
    body = rows[len(header) :]
    lines = ["| " + " | ".join(cell.replace("|", "\\|") for cell in row) + " |" for row in header]
    lines.append("|" + " --- |" * len(header[-1]))
    lines += ["| " + " | ".join(cell.replace("|", "\\|") for cell in row) + " |" for row in body]
    return "\n".join(lines)


def split_table(block: dict[str, Any], config: ChunkingConfig, count_tokens: Callable[[str], int]) -> list[str]:
    """Markdown pieces. Each piece is the header rows plus as many whole body rows as fit."""
    rows, header_rows = block.get("rows", []), block.get("header_rows", 1)
    whole = to_markdown(rows, header_rows)
    if count_tokens(whole) <= config.target_tokens:
        return [whole]
    # TODO: group body rows under target_tokens (a single huge row is its own piece), each with the header.
    raise NotImplementedError
