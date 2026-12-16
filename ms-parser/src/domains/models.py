"""Entities of the parser. No third-party imports. Block shapes follow the canonical document (see README)."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class FileKind(StrEnum):
    PDF = "pdf"
    DOCX = "docx"
    DOC = "doc"
    XLSX = "xlsx"
    XLS = "xls"
    CSV = "csv"
    TEXT = "text"  # txt and md


@dataclass(frozen=True)
class ObjectLocation:
    bucket: str
    key: str


@dataclass(frozen=True)
class PageStats:
    """What a parser measured on one page, so the domain can decide on OCR."""

    page: int
    chars: int
    bad_chars: int
    image_count: int
    image_area_ratio: float  # 0..1 of the page covered by images
    label: str | None = None  # sheet name or printed page label


@dataclass
class ParsedContent:
    """What a format parser returns: blocks in reading order plus per-page stats."""

    blocks: list[dict[str, Any]] = field(default_factory=list)
    pages: list[PageStats] = field(default_factory=list)
