from __future__ import annotations

from dataclasses import dataclass

from src.domains import UserContext


@dataclass(frozen=True)
class RetrieveEvidenceRequest:
    queries: tuple[str, ...]
    user: UserContext
    top_n: int | None = None  # the service default when None
