"""Entities of the OCR service. No third-party imports."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


@dataclass(frozen=True)
class ObjectLocation:
    bucket: str
    key: str


class ReadMethod(StrEnum):
    CLAUDE = "claude"
    TEXTRACT = "textract"
    MIXED = "mixed"  # file level only: some pages each way


@dataclass(frozen=True)
class PageImage:
    page: int  # 1-based
    media_type: str  # "image/png" or "image/jpeg"
    data: bytes


@dataclass(frozen=True)
class OcrPage:
    """One page read, as canonical-document blocks (the format ms-parser writes too)."""

    page: int
    method: ReadMethod
    confidence: float
    blocks: list[dict[str, Any]] = field(default_factory=list)
