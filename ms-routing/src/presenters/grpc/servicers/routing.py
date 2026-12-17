from __future__ import annotations

from typing import Any

from rag.routing.v1 import routing_pb2, routing_pb2_grpc

from src.applications.dtos import RouteQueriesRequest
from src.domains import ConversationState, Handoff, Query, QueryDecision, Signal, Turn, UserContext
from src.presenters.grpc.dependencies import ServerState, get_route_queries_use_case
from src.presenters.grpc.error_mapping import map_errors


def _optional(message: Any, name: str) -> str | None:
    return getattr(message, name) if message.HasField(name) else None


def _to_app_request(request: routing_pb2.RouteRequest) -> RouteQueriesRequest:
    return RouteQueriesRequest(
        interaction_id=request.interaction_id,
        user=UserContext(
            user_id=request.user.user_id,
            tenant=request.user.tenant,
            roles=tuple(request.user.roles),
            groups=tuple(request.user.groups),
        ),
        masked_message=request.masked_message,
        queries=tuple(
            Query(
                question_id=q.question_id,
                query=q.query,
                label=q.label,
                topic=q.topic,
                needs_reasoning=q.needs_reasoning,
                reasoning_hints=tuple(q.reasoning_hints),
                faq_id=_optional(q, "faq_id"),
                faq_question=_optional(q, "faq_question"),
                language=_optional(q, "language"),
            )
            for q in request.queries
        ),
        history=tuple(Turn(role=t.role, content=t.content) for t in request.history),
        state=ConversationState(
            case_open=request.state.case_open,
            clarifications_asked=request.state.clarifications_asked,
            refused_before=request.state.refused_before,
        ),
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


def _to_proto(decision: QueryDecision) -> routing_pb2.QueryDecision:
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


class RoutingServicer(routing_pb2_grpc.RoutingServiceServicer):  # type: ignore[misc]
    def __init__(self, state: ServerState) -> None:
        self._state = state

    @map_errors
    async def Route(self, request: routing_pb2.RouteRequest, context: Any) -> routing_pb2.RouteResponse:  # noqa: N802
        use_case = get_route_queries_use_case(self._state)
        response = await use_case.execute(_to_app_request(request))
        return routing_pb2.RouteResponse(
            policy_version=response.policy_version,
            scope_version=response.scope_version,
            turn=routing_pb2.TurnDecision(
                hold_answers=response.turn.hold_answers, handoff=_handoff(response.turn.handoff)
            ),
            parts=[_to_proto(part) for part in response.parts],
            model_id=response.model_id,
            prompt_version=response.prompt_version,
            degraded=response.degraded,
        )
