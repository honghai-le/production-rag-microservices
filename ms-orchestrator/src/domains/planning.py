"""The orchestrator's rules around its one model call. The policy is ms-routing's (config/policy.yaml).

- Before the call, on the whole masked message: an emergency-stop phrase stops the turn, and a hard
  handoff phrase of a kind that holds every answer (the policy's exclusive signals) hands it off.
  The answer is known, so the model is not called.
- After the call, for each part: tier-1 rules run on the model's labels exactly as in ms-routing.
  An emergency stop or a hard handoff is final. Otherwise the model's proposal is checked like
  ms-routing's reasoning tier, and the rules' own decision is a floor: when it is stricter, it stands.
- When the model fails: the whole turn goes to a person. No route is ever guessed.
"""

from __future__ import annotations

from dataclasses import replace

from .labels import UNLABELLED
from .models import Action, ConversationState, Query, QueryDecision, Tier
from .policy import Policy
from .reasoning import Proposal, checked_decision
from .rules import first_pass
from .scope import OTHER_TOPIC, Scope
from .text import find_phrase

# How far an action is from answering. A higher number never loses to a lower one.
STRICTNESS = {Action.STOPPED: 4, Action.HANDOFF: 3, Action.REFUSE: 2, Action.CLARIFY: 1}

# Handoff reason code when the model failed (see Handoff.reasons in protos/rag/routing/v1).
PLANNER_UNAVAILABLE = "planner_unavailable"


def whole_message(message: str) -> Query:
    """The turn as one unlabelled question, for the decisions made without the model."""
    return Query(question_id="q1", query=message, label=UNLABELLED, topic=OTHER_TOPIC)


def before_model(message: str, *, policy: Policy) -> QueryDecision | None:
    """The decision for the whole turn when the message alone settles it, else None."""
    question = whole_message(message)
    if find_phrase(message, policy.emergency_stop.keywords):
        return _rules(question, Action.STOPPED, ("stop.keyword",))
    for reason, phrases in policy.handoff.keywords.items():
        # Only the kinds that hold every answer: for the others (a person asked for, say) the rest of
        # the message is still answered, so the model still splits it.
        if reason in policy.exclusive_reasons and find_phrase(message, phrases):
            handoff = policy.handoff_for((reason,), OTHER_TOPIC)
            return _rules(question, Action.HANDOFF, (f"keyword.{reason}",), handoff=handoff)
    return None


def decide_part(
    question: Query,
    proposal: Proposal,
    *,
    policy: Policy,
    scope: Scope,
    state: ConversationState,
    message: str,
) -> QueryDecision:
    first = first_pass(question, policy=policy, scope=scope, state=state, message=message)
    if first.final:
        return first.decision
    reasoned = checked_decision(question, proposal, policy=policy, scope=scope, state=state, message=message)
    floor = first.decision
    if STRICTNESS.get(floor.action, 0) > STRICTNESS.get(reasoned.action, 0):
        # For example a refused topic the model proposed to search: the rules refuse it.
        return replace(floor, reasons=(*floor.reasons, *reasoned.reasons, "rules.floor"), signals=reasoned.signals)
    return reasoned


def unavailable(question: Query, *, policy: Policy) -> QueryDecision:
    """The model failed, declined, timed out or returned nothing usable: a person takes the turn."""
    return QueryDecision(
        question_id=question.question_id,
        action=Action.HANDOFF,
        tier=Tier.DEGRADED,
        topic=question.topic,
        reasons=("planner.unavailable",),
        handoff=policy.handoff_for((PLANNER_UNAVAILABLE,), question.topic),
    )


def _rules(question: Query, action: Action, reasons: tuple[str, ...], **fields: object) -> QueryDecision:
    return QueryDecision(
        question_id=question.question_id,
        action=action,
        tier=Tier.RULES,
        topic=question.topic,
        reasons=reasons,
        **fields,  # type: ignore[arg-type]
    )
