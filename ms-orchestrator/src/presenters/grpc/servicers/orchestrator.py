from __future__ import annotations

from typing import Any

from rag.orchestrator.v1 import orchestrator_pb2, orchestrator_pb2_grpc
from rag.query_translator.v1 import query_translator_pb2
from rag.routing.v1 import routing_pb2

from src.applications.dtos import PlanTurnRequest
from src.domains import UNLABELLED, ConversationState, Handoff, PlannedPart, QueryDecision, Signal, Turn, UserContext
from src.presenters.grpc.dependencies import ServerState, get_plan_turn_use_case
from src.presenters.grpc.error_mapping import map_errors


def _to_app_request(request: orchestrator_pb2.PlanTurnRequest) -> PlanTurnRequest:
    return PlanTurnRequest(
        interaction_id=request.interaction_id,
        user=UserContext(
            user_id=request.user.user_id,
            tenant=request.user.tenant,
            roles=tuple(request.user.roles),
            groups=tuple(request.user.groups),
        ),
        masked_message=request.masked_message,
        history=tuple(Turn(role=t.role, content=t.content) for t in request.history),
        state=ConversationState(
            case_open=request.state.case_open,
            clarifications_asked=request.state.clarifications_asked,
            refused_before=request.state.refused_before,
        ),
        has_attachments=request.has_attachments,
    )


def _enum(enum: Any, prefix: str, value: str) -> int:
    return int(enum.Value(f"{prefix}_{value.upper()}"))


def _handoff(handoff: Handoff | None) -> routing_pb2.Handoff | None:
    if handoff is None:
        return None
    return routing_pb2.Handoff(
        reasons=list(handoff.reasons),
        priority=_enum(routing_pb2.Priority, "PRIORITY", handoff.priority),
        queue=handoff.queue,
    )


def _signal(signal: Signal) -> routing_pb2.Signal:
    return routing_pb2.Signal(
        type=_enum(routing_pb2.SignalType, "SIGNAL_TYPE", signal.type),
        strength=_enum(routing_pb2.Strength, "STRENGTH", signal.strength),
        quote=signal.quote,
        quote_verified=signal.quote_verified,
    )


def _decision(decision: QueryDecision) -> routing_pb2.QueryDecision:
    return routing_pb2.QueryDecision(
        question_id=decision.question_id,
        action=_enum(routing_pb2.Action, "ACTION", decision.action),
        tier=_enum(routing_pb2.Tier, "TIER", decision.tier),
        topic=decision.topic,
        reasons=list(decision.reasons),
        signals=[_signal(s) for s in decision.signals],
        plan=0 if decision.plan == "none" else _enum(routing_pb2.Plan, "PLAN", decision.plan),
        search_queries=list(decision.search_queries),
        faq_id=decision.faq_id,
        handoff=_handoff(decision.handoff),
    )


def _part(part: PlannedPart) -> orchestrator_pb2.PlannedPart:
    question = part.question
    # A turn stopped, held or handed off without the model has one unlabelled part: UNSPECIFIED.
    label = 0 if question.label == UNLABELLED else _enum(query_translator_pb2.QueryLabel, "QUERY_LABEL", question.label)
    return orchestrator_pb2.PlannedPart(
        question=orchestrator_pb2.Question(
            question_id=question.question_id,
            query=question.query,
            label=label,
            topic=question.topic,
            language=question.language,
            faq_id=question.faq_id,
            faq_question=question.faq_question,
        ),
        decision=_decision(part.decision),
    )


class OrchestratorServicer(orchestrator_pb2_grpc.OrchestratorServiceServicer):  # type: ignore[misc]
    def __init__(self, state: ServerState) -> None:
        self._state = state

    @map_errors
    async def PlanTurn(  # noqa: N802
        self, request: orchestrator_pb2.PlanTurnRequest, context: Any
    ) -> orchestrator_pb2.PlanTurnResponse:
        use_case = get_plan_turn_use_case(self._state)
        response = await use_case.execute(_to_app_request(request))
        return orchestrator_pb2.PlanTurnResponse(
            policy_version=response.policy_version,
            scope_version=response.scope_version,
            faq_version=response.faq_version,
            turn=routing_pb2.TurnDecision(
                hold_answers=response.turn.hold_answers, handoff=_handoff(response.turn.handoff)
            ),
            parts=[_part(part) for part in response.parts],
            model_id=response.model_id,
            prompt_version=response.prompt_version,
            degraded=response.degraded,
        )
