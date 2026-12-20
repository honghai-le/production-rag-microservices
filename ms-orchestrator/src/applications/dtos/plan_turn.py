from __future__ import annotations

from dataclasses import dataclass

from src.domains import ConversationState, PlannedPart, Turn, TurnDecision, UserContext


@dataclass(frozen=True)
class PlanTurnRequest:
    interaction_id: str
    user: UserContext
    masked_message: str  # already masked by ms-guardrail
    history: tuple[Turn, ...] = ()
    state: ConversationState = ConversationState()
    has_attachments: bool = False


@dataclass(frozen=True)
class PlanTurnResponse:
    policy_version: str
    scope_version: str
    faq_version: str
    turn: TurnDecision
    parts: tuple[PlannedPart, ...]  # in the message's order; never empty
    model_id: str | None = None  # set when the model ran
    prompt_version: str | None = None
    degraded: bool = False  # the model failed: one part, handed off
