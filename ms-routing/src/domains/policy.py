"""Routing policy (policy/policy.yaml): the rules of tier 1 and the limits tier 2 must respect."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from .models import PRIORITY_ORDER, Action, Handoff, Priority, SignalType


@dataclass(frozen=True)
class EmergencyStop:
    """Topics, labels or phrases switched off by the service owner, without a deploy."""

    topics: frozenset[str] = frozenset()
    labels: frozenset[str] = frozenset()
    keywords: tuple[str, ...] = ()


@dataclass(frozen=True)
class HandoffRules:
    labels: frozenset[str]  # translator labels that always go to a person
    keywords: Mapping[str, tuple[str, ...]]  # reason code -> phrases that always go to a person
    signals: frozenset[SignalType]  # strong signals that hand off
    exclusive_signals: frozenset[SignalType]  # strong signals that hold every answer of the turn
    priorities: Mapping[str, Priority]  # reason code -> priority; others are normal
    queues: Mapping[str, str]  # topic -> queue
    default_queue: str
    clarify_limit: int  # clarifying questions per conversation before a handoff


@dataclass(frozen=True)
class Policy:
    version: str
    emergency_stop: EmergencyStop
    handoff: HandoffRules
    label_actions: Mapping[str, Action]
    review_keywords: tuple[str, ...] = ()  # not a handoff on their own: the reasoning tier looks
    max_search_queries: int = 4
    exclusive_reasons: frozenset[str] = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "exclusive_reasons", frozenset(s.value for s in self.handoff.exclusive_signals))

    def handoff_for(self, reasons: Iterable[str], topic: str) -> Handoff:
        unique = tuple(dict.fromkeys(reasons))
        priorities = [self.handoff.priorities.get(reason, Priority.NORMAL) for reason in unique]
        return Handoff(
            reasons=unique,
            priority=max(priorities, key=PRIORITY_ORDER.index, default=Priority.NORMAL),
            queue=self.handoff.queues.get(topic, self.handoff.default_queue),
        )
