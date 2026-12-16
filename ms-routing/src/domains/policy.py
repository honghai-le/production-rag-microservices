"""The routing policy and its ordered checks. Pure domain logic: easy to test, no I/O."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from src.domains.models import LabeledQuery, RoutingDecision, Scenario, UserContext


@dataclass(frozen=True)
class FixedAnswer:
    answer_id: str
    match: tuple[str, ...]  # phrases, compared on normalized text
    answer: str
    audiences: tuple[str, ...]
    valid_until: date


@dataclass(frozen=True)
class Policy:
    version: str
    stop_labels: frozenset[str]
    stop_keywords: tuple[str, ...]
    stop_notice: str
    handoff_labels: frozenset[str]
    handoff_keywords: tuple[str, ...]
    fixed_answers: tuple[FixedAnswer, ...]
    label_scenarios: dict[str, Scenario]


def decide(query: LabeledQuery, user: UserContext, policy: Policy, *, today: date) -> RoutingDecision:
    """Apply the checks in order; the first match wins."""
    for check in (_emergency_stop, _mandatory_handoff, _fixed_answer, _by_label):
        decision = check(query, user, policy, today)
        if decision is not None:
            return decision
    return _decision(query, policy, Scenario.CLARIFY, "label.unknown")


def _emergency_stop(query: LabeledQuery, user: UserContext, policy: Policy, today: date) -> RoutingDecision | None:
    # TODO: match query.label against policy.stop_labels and the normalized text against stop_keywords.
    raise NotImplementedError


def _mandatory_handoff(query: LabeledQuery, user: UserContext, policy: Policy, today: date) -> RoutingDecision | None:
    # TODO: label in handoff_labels -> "handoff.label"; keyword match -> "handoff.keyword".
    raise NotImplementedError


def _fixed_answer(query: LabeledQuery, user: UserContext, policy: Policy, today: date) -> RoutingDecision | None:
    # TODO: match on normalized text, the user's roles against audiences, and valid_until >= today.
    raise NotImplementedError


def _by_label(query: LabeledQuery, user: UserContext, policy: Policy, today: date) -> RoutingDecision | None:
    scenario = policy.label_scenarios.get(query.label)
    return None if scenario is None else _decision(query, policy, scenario, f"label.{query.label}")


def _decision(
    query: LabeledQuery, policy: Policy, scenario: Scenario, reason: str, answer: str | None = None
) -> RoutingDecision:
    return RoutingDecision(
        query=query.query,
        label=query.label,
        scenario=scenario,
        reason_code=reason,
        policy_version=policy.version,
        fixed_answer=answer,
    )
