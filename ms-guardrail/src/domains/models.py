from __future__ import annotations

from enum import StrEnum


class Verdict(StrEnum):
    ALLOWED = "allowed"
    BLOCKED = "blocked"


class Source(StrEnum):
    """Which side of the model the text is on: Bedrock Guardrails applies different policies."""

    INPUT = "INPUT"  # text from the user or a document
    OUTPUT = "OUTPUT"  # text a model wrote
