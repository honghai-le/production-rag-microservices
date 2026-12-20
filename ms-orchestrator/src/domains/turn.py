"""One decision for the whole turn, from the decisions of its parts. Same as ms-routing's."""

from __future__ import annotations

from collections.abc import Sequence

from .models import Action, QueryDecision, Strength, TurnDecision
from .policy import Policy
from .text import find_phrase


def merge_turn(parts: Sequence[QueryDecision], *, policy: Policy, message: str) -> TurnDecision:
    reasons: list[str] = []
    topic = ""
    # Safety net on the whole masked message: the model may have rewritten a hard phrase away.
    for reason, phrases in policy.handoff.keywords.items():
        if find_phrase(message, phrases):
            reasons.append(reason)
    for part in parts:
        if part.action is Action.HANDOFF and part.handoff:
            reasons.extend(part.handoff.reasons)
            topic = topic or part.topic

    strong_exclusive = any(
        signal.strength is Strength.STRONG and signal.type in policy.handoff.exclusive_signals
        for part in parts
        for signal in part.signals
    )
    hold = strong_exclusive or any(reason in policy.exclusive_reasons for reason in reasons)
    handoff = policy.handoff_for(reasons, topic) if reasons else None
    return TurnDecision(hold_answers=hold, handoff=handoff)
