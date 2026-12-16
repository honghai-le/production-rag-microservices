"""Groups canonical-document blocks into sections by heading."""

from __future__ import annotations

from typing import Any

from .models import Section


def split_into_sections(blocks: list[dict[str, Any]]) -> list[Section]:
    # TODO: start a new section at every heading; section_path = the heading stack (level-aware);
    # tables and figures stay in the section where they appear.
    raise NotImplementedError


def context_header(title: str, section_path: tuple[str, ...]) -> str:
    return " > ".join((title, *section_path)) if section_path else title
