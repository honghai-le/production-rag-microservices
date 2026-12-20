"""FAQ entries as the planning model sees them (config/faq.yaml): questions only, never the answers.

The answers stay with ms-retriever. The model only says which entry answers a question; it never
writes or rewords the approved text.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date


@dataclass(frozen=True)
class FaqEntry:
    entry_id: str  # UUID: never changes, even when the wording does
    topic: str
    question: str
    alternates: tuple[str, ...]
    valid_until: date


@dataclass(frozen=True)
class FaqCatalog:
    version: str
    entries: tuple[FaqEntry, ...]

    def prompt_entries(self, today: date) -> dict[str, FaqEntry]:
        """The entries still valid today under short ids (F001, F002, ...), in file order.

        The prompt shows the short id and code maps it back to the UUID, so the model never has to
        copy a 36-character UUID. Prompt and mapping come from the same snapshot, so they always agree.
        """
        active = [entry for entry in self.entries if entry.valid_until >= today]
        return {f"F{number:03d}": entry for number, entry in enumerate(active, start=1)}


EMPTY_FAQ = FaqCatalog(version="none", entries=())
