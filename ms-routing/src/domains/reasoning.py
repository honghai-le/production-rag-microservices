"""Tier 2's proposals, and the checks code runs on them before they become decisions.

The reasoning tier proposes; code decides. It cannot stop a topic, cannot answer from an FAQ entry
the translator did not match, cannot invent a topic, and cannot talk a strong handoff signal away.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from .models import Action, ConversationState, Plan, Query, QueryDecision, Signal, SignalType, Strength, Tier
from .policy import Policy
from .rules import clarify_or_handoff
from .scope import Scope
from .text import normalize, quote_in

# Actions the reasoning tier may propose. STOPPED comes from the emergency stop only.
PROPOSABLE_ACTIONS = tuple(action for action in Action if action is not Action.STOPPED)

# Why the reasoning tier chose its action. Becomes the reason code "reasoned.<reason>".
REASONS = (
    "answerable",  # the knowledge base should answer it
    "faq_fits",  # the FAQ candidate answers the whole query as asked
    "faq_does_not_fit",  # the FAQ candidate answers a nearby question only
    "out_of_scope",
    "needs_detail",  # a detail is missing to answer
    "social",
    "needs_person",
    "unclear_intent",
)


@dataclass(frozen=True)
class ProposedSignal:
    type: SignalType
    strength: Strength
    quote: str


@dataclass(frozen=True)
class Proposal:
    """What the reasoning tier proposes for one query, before code checks it."""

    question_id: str
    action: Action
    reason: str
    topic: str
    signals: tuple[ProposedSignal, ...]
    plan: Plan
    search_queries: tuple[str, ...]


def checked_decision(
    query: Query,
    proposal: Proposal,
    *,
    policy: Policy,
    scope: Scope,
    state: ConversationState,
    message: str,
) -> QueryDecision:
    topic = proposal.topic if proposal.topic in scope.topic_ids() else query.topic
    signals = tuple(Signal(s.type, s.strength, s.quote, quote_in(message, s.quote)) for s in proposal.signals)
    strong = {s.type for s in signals if s.strength is Strength.STRONG}
    reasons: list[str] = [f"reasoned.{proposal.reason}"]
    action = proposal.action if proposal.action in PROPOSABLE_ACTIONS else Action.CLARIFY

    # Precedence: a strong handoff signal wins over what the model chose, verified quote or not.
    handoff_signals = sorted(strong & policy.handoff.signals)
    if handoff_signals:
        action = Action.HANDOFF
        reasons += [f"signal.{signal}" for signal in handoff_signals]
    elif SignalType.MISSING_DETAIL in strong and action in (Action.SEARCH, Action.ANSWER_FAQ):
        action = Action.CLARIFY
        reasons.append("signal.missing_detail")

    if action is Action.ANSWER_FAQ and not query.faq_id:
        action = Action.SEARCH
        reasons.append("faq.no_candidate")

    base = QueryDecision(
        question_id=query.question_id, action=action, tier=Tier.REASONED, topic=topic, reasons=(), signals=signals
    )
    if action is Action.CLARIFY:
        decision = clarify_or_handoff(
            query, tuple(reasons), policy=policy, state=state, tier=Tier.REASONED, topic=topic
        )
        return replace(decision, signals=signals)
    if action is Action.HANDOFF:
        codes = [str(signal) for signal in handoff_signals] or ["needs_person"]
        return replace(base, reasons=tuple(reasons), handoff=policy.handoff_for(codes, topic))
    if action is Action.ANSWER_FAQ:
        return replace(base, reasons=tuple(reasons), faq_id=query.faq_id)
    if action is Action.SEARCH:
        plan = proposal.plan if proposal.plan is not Plan.NONE else Plan.SINGLE_LOOKUP
        return replace(
            base,
            reasons=tuple(reasons),
            plan=plan,
            search_queries=_search_queries(proposal.search_queries, query.query, policy.max_search_queries),
        )
    return replace(base, reasons=tuple(reasons))


def degraded(decision: QueryDecision) -> QueryDecision:
    """The rules' decision, marked as used because the reasoning tier failed."""
    return replace(decision, tier=Tier.DEGRADED, reasons=(*decision.reasons, "reasoning.unavailable"))


def _search_queries(proposed: tuple[str, ...], original: str, limit: int) -> tuple[str, ...]:
    unique: dict[str, str] = {}
    for text in proposed:
        if text.strip():
            unique.setdefault(normalize(text), text.strip())
    return tuple(unique.values())[:limit] or (original,)
