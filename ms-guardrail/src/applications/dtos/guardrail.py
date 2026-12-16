from __future__ import annotations

from dataclasses import dataclass

from src.domains import Verdict


@dataclass(frozen=True)
class CheckInputRequest:
    interaction_id: str
    text: str  # raw: only this service reads it


@dataclass(frozen=True)
class CheckOutputRequest:
    interaction_id: str
    text: str


@dataclass(frozen=True)
class UnmaskRequest:
    interaction_id: str
    text: str
    allowed_types: frozenset[str]


@dataclass(frozen=True)
class ScanContentRequest:
    document_id: str
    text: str


@dataclass(frozen=True)
class GuardResponse:
    verdict: Verdict
    reasons: tuple[str, ...] = ()
    masked_text: str | None = None  # CheckInput, when allowed
    pii_types: tuple[str, ...] = ()  # ScanContent


@dataclass(frozen=True)
class UnmaskResponse:
    text: str
