from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class ContentScanResult:
    allowed: bool
    reasons: tuple[str, ...]
    pii_types: tuple[str, ...]


class ContentScannerPort(Protocol):
    def scan(self, document_id: str, text: str) -> ContentScanResult:
        """ms-guardrail ScanContent. Raise DependencyUnavailableError when it cannot answer: the step is retried."""
