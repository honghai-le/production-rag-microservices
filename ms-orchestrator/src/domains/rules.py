"""Tier 1: the policy's rules, in code. Fast, deterministic and the same for every model.

Order of checks for one query:
1. Emergency stop (topic, label or phrase)       -> STOPPED, final
2. Hard handoff (label or phrase)                -> HANDOFF, final, before any FAQ match
3. Refused topic                                 -> REFUSE
4. FAQ match on a knowledge question             -> ANSWER_FAQ
5. The label's action (clarify limit applies)    -> SEARCH, CLARIFY, CHITCHAT, REFUSE, HANDOFF
An unknown label goes to CLARIFY. Unless the decision is final, the escalation checks may send the
query to the reasoning tier; the rules' decision is then the fallback when that tier fails.

Copied from ms-routing (keep the two in step). ms-orchestrator ignores the escalation reasons: every
part already has the model's proposal, and the rules' decision is its floor (domains/planning.py).
"""

from __future__ import annotations

from dataclasses import dataclass

from .models import Action, ConversationState, Plan, Query, QueryDecision, Tier
from .policy import Policy
from .scope import OTHER_TOPIC, Scope
from .text import find_phrase

KNOWLEDGE_QUESTION = "knowledge_question"
UNCLEAR = "unclear"


@dataclass(frozen=True)
class FirstPass:
    decision: QueryDecision  # final, or the fallback if the reasoning tier fails
    escalate: tuple[str, ...]  # why the reasoning tier should look; empty when the rules settle it
    final: bool  # emergency stop or hard handoff: neither tier changes it, and it is never audited


def first_pass(query: Query, *, policy: Policy, scope: Scope, state: ConversationState, message: str) -> FirstPass:
    stop = policy.emergency_stop
    if query.topic in stop.topics:
        return _final(query, Action.STOPPED, ("stop.topic",))
    if query.label in stop.labels:
        return _final(query, Action.STOPPED, ("stop.label",))
    if find_phrase(query.query, stop.keywords):
        return _final(query, Action.STOPPED, ("stop.keyword",))

    if query.label in policy.handoff.labels:
        return _final(query, Action.HANDOFF, (f"label.{query.label}",), policy=policy, handoff_reasons=(query.label,))
    for reason, phrases in policy.handoff.keywords.items():
        if find_phrase(query.query, phrases):
            return _final(query, Action.HANDOFF, (f"keyword.{reason}",), policy=policy, handoff_reasons=(reason,))

    return FirstPass(
        decision=rules_decision(query, policy=policy, scope=scope, state=state),
        escalate=escalation_reasons(query, policy=policy, state=state, message=message),
        final=False,
    )


def rules_decision(query: Query, *, policy: Policy, scope: Scope, state: ConversationState) -> QueryDecision:
    if query.topic in scope.refused_ids():
        return _decision(query, Action.REFUSE, ("topic.refused",))
    if query.label == KNOWLEDGE_QUESTION and query.faq_id:
        return _decision(query, Action.ANSWER_FAQ, ("faq.match",), faq_id=query.faq_id)

    action = policy.label_actions.get(query.label)
    if action is None:
        return clarify_or_handoff(query, ("label.unknown",), policy=policy, state=state, tier=Tier.RULES)
    reasons = (f"label.{query.label}",)
    if action is Action.CLARIFY:
        return clarify_or_handoff(query, reasons, policy=policy, state=state, tier=Tier.RULES)
    if action is Action.SEARCH:
        return _decision(query, action, reasons, plan=Plan.SINGLE_LOOKUP, search_queries=(query.query,))
    if action is Action.HANDOFF:
        return _decision(query, action, reasons, handoff=policy.handoff_for((query.label,), query.topic))
    return _decision(query, action, reasons)


def clarify_or_handoff(
    query: Query, reasons: tuple[str, ...], *, policy: Policy, state: ConversationState, tier: Tier, topic: str = ""
) -> QueryDecision:
    """CLARIFY, unless the conversation already had clarify_limit clarifying questions: then a person helps."""
    topic = topic or query.topic
    if state.clarifications_asked >= policy.handoff.clarify_limit:
        return _decision(
            query,
            Action.HANDOFF,
            (*reasons, "clarify_limit"),
            tier=tier,
            topic=topic,
            handoff=policy.handoff_for(("clarify_limit",), topic),
        )
    return _decision(query, Action.CLARIFY, reasons, tier=tier, topic=topic)


def escalation_reasons(query: Query, *, policy: Policy, state: ConversationState, message: str) -> tuple[str, ...]:
    reasons: list[str] = []
    if query.needs_reasoning:
        reasons.append("needs_reasoning")
        reasons.extend(f"hint.{hint}" for hint in query.reasoning_hints)
    if find_phrase(query.query, policy.review_keywords) or find_phrase(message, policy.review_keywords):
        reasons.append("review_keyword")
    if query.label == UNCLEAR:
        reasons.append("label.unclear")
    elif query.label not in policy.label_actions:
        reasons.append("label.unknown")
    if query.label == KNOWLEDGE_QUESTION and query.topic == OTHER_TOPIC:
        reasons.append("topic.other")
    if state.case_open:
        reasons.append("state.case_open")
    if state.refused_before:
        reasons.append("state.refused_before")
    if state.clarifications_asked:
        reasons.append("state.clarified_before")
    return tuple(reasons)


def _final(
    query: Query,
    action: Action,
    reasons: tuple[str, ...],
    *,
    policy: Policy | None = None,
    handoff_reasons: tuple[str, ...] = (),
) -> FirstPass:
    handoff = policy.handoff_for(handoff_reasons, query.topic) if policy and handoff_reasons else None
    return FirstPass(decision=_decision(query, action, reasons, handoff=handoff), escalate=(), final=True)


def _decision(
    query: Query,
    action: Action,
    reasons: tuple[str, ...],
    *,
    tier: Tier = Tier.RULES,
    topic: str = "",
    **fields: object,
) -> QueryDecision:
    return QueryDecision(
        question_id=query.question_id,
        action=action,
        tier=tier,
        topic=topic or query.topic,
        reasons=reasons,
        **fields,  # type: ignore[arg-type]
    )
