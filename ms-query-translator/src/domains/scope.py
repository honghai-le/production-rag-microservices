"""The assistant's scope (config/scope.yaml): its purpose, the topics it covers and the topics it refuses."""

from __future__ import annotations

from dataclasses import dataclass

OTHER_TOPIC = "other"  # returned when no topic of the scope fits


@dataclass(frozen=True)
class Topic:
    topic_id: str
    description: str
    examples: tuple[str, ...] = ()


@dataclass(frozen=True)
class Scope:
    version: str
    purpose: str
    covered: tuple[Topic, ...]
    refused: tuple[Topic, ...]

    def topic_ids(self) -> tuple[str, ...]:
        """Every topic the translator may return: covered, then refused, then "other"."""
        return (*(t.topic_id for t in self.covered), *(t.topic_id for t in self.refused), OTHER_TOPIC)
