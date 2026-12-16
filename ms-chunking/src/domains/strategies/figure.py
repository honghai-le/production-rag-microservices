"""Figures: one chunk per figure, the image plus its caption and description."""

from __future__ import annotations

from typing import Any


def figure_text(block: dict[str, Any]) -> str:
    parts = [block.get("caption", ""), block.get("description", "")]
    return "\n".join(part for part in parts if part).strip() or "Figure"
