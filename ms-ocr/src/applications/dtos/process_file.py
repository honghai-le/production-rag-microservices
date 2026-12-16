from __future__ import annotations

from dataclasses import dataclass

from src.domains import ObjectLocation, ReadMethod


@dataclass(frozen=True)
class ProcessFileRequest:
    document_id: str
    document_version: str
    source: ObjectLocation
    output: ObjectLocation  # where the canonical document is written
    pages: tuple[int, ...] = ()  # 1-based; empty means every page


@dataclass(frozen=True)
class ProcessFileResponse:
    output: ObjectLocation
    pages: int
    method: ReadMethod
    model: str
    prompt_version: str
