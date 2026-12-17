"""Entities of the retriever. No third-party imports."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class UserContext:
    """Over gRPC, sent by ms-chatbot from its verified token. Over MCP, taken from the caller's token.

    Access filters are built from this, never from a model or a tool argument.
    """

    user_id: str
    tenant: str
    groups: tuple[str, ...] = ()
    roles: tuple[str, ...] = ()


@dataclass(frozen=True)
class Passage:
    """One chunk from the knowledge index, with everything a citation needs."""

    chunk_id: str
    document_id: str
    document_version: str
    title: str
    text: str
    page: int | None
    source_uri: str
    score: float = 0.0
    matched_queries: tuple[int, ...] = ()  # indexes into Evidence.coverage


@dataclass(frozen=True)
class QueryCoverage:
    query: str
    best_score: float
    sufficient: bool


@dataclass(frozen=True)
class Evidence:
    passages: tuple[Passage, ...]
    coverage: tuple[QueryCoverage, ...]
    sufficient: bool
    index_version: str


@dataclass(frozen=True)
class FaqEntry:
    entry_id: str  # a UUID that never changes
    topic: str
    question: str
    answer: str
    audiences: tuple[str, ...]  # roles that may see it; empty means everyone
    valid_until: date

    def visible_to(self, user: UserContext, today: date) -> bool:
        if today > self.valid_until:
            return False
        return not self.audiences or bool(set(self.audiences) & set(user.roles))


@dataclass(frozen=True)
class FaqCatalog:
    version: str
    entries: tuple[FaqEntry, ...]

    def find(self, entry_id: str) -> FaqEntry | None:
        return next((entry for entry in self.entries if entry.entry_id == entry_id), None)
