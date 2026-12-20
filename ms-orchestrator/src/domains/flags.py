"""Feature flags read on every turn, and the planner strategy they pick.

Deployed, the flags come from an AppConfig feature-flag profile, so a strategy can be switched (or
rolled out to a share of tasks) without a new image or a restart. Locally there is no flag, and the
default strategy from the environment applies.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class PlannerStrategy(StrEnum):
    SINGLE = "single"  # one Haiku call, from the prompt alone
    AGENT = "agent"  # a Sonnet loop that may check the knowledge base before it submits


# On: the agent strategy. Off: the single strategy. Not set: the default strategy.
AGENT_PLANNER_FLAG = "orchestrator_agent_planner"


@dataclass(frozen=True)
class FeatureFlags:
    version: str  # identifies the document, for the logs
    agent_planner: bool | None = None


def planner_strategy(flags: FeatureFlags | None, *, default: PlannerStrategy) -> PlannerStrategy:
    """The strategy for this turn: the flag when it is set, otherwise the default."""
    if flags is None or flags.agent_planner is None:
        return default
    return PlannerStrategy.AGENT if flags.agent_planner else PlannerStrategy.SINGLE
