"""RouterPort over gRPC."""

from __future__ import annotations

import grpc
from rag.routing.v1 import routing_pb2 as pb2
from rag.routing.v1 import routing_pb2_grpc as pb2_grpc

from src.applications.errors import DependencyUnavailableError
from src.applications.ports import RouteInput, RoutingResult
from src.domains import Action, ConversationState, Handoff, Plan, QueryDecision, TurnDecision, UserContext
from src.infrastructures.grpc_clients.channel import create_channel, outgoing_metadata

SERVICE = "rag.routing.v1.RoutingService"
ACTIONS = {pb2.Action.Value(f"ACTION_{a.value.upper()}"): a for a in Action}
PLANS = {pb2.Plan.Value(f"PLAN_{p.value.upper()}"): p for p in Plan if p is not Plan.NONE}


def _name(enum: object, prefix: str, value: int) -> str:
    return enum.Name(value).removeprefix(prefix).lower()  # type: ignore[attr-defined]


class GrpcRoutingClient:
    def __init__(self, target: str, *, timeout: float, max_message_bytes: int) -> None:
        self._channel = create_channel(target, service=SERVICE, max_message_bytes=max_message_bytes)
        self._stub = pb2_grpc.RoutingServiceStub(self._channel)
        self._timeout = timeout  # above ms-routing's reasoning timeout

    async def route(self, request: RouteInput) -> RoutingResult:
        message = pb2.RouteRequest(
            interaction_id=request.interaction_id,
            user=user_context(request.user),
            masked_message=request.masked_message,
            history=[pb2.Turn(role=t.role, content=t.content) for t in request.history],
            state=conversation_state(request.state),
            queries=[
                pb2.Query(
                    question_id=q.question_id,
                    query=q.query,
                    label=q.label,
                    topic=q.topic,
                    needs_reasoning=q.needs_reasoning,
                    reasoning_hints=list(q.reasoning_hints),
                    faq_id=q.faq_id,
                    faq_question=q.faq_question,
                    language=q.language,
                )
                for q in request.queries
            ],
        )
        try:
            response = await self._stub.Route(message, timeout=self._timeout, metadata=outgoing_metadata())
        except grpc.aio.AioRpcError as exc:
            raise DependencyUnavailableError(
                "ms-routing Route failed.", detail={"status": exc.code().name}, cause=exc
            ) from exc
        turn = response.turn
        return RoutingResult(
            turn=TurnDecision(
                hold_answers=turn.hold_answers,
                handoff=parse_handoff(turn.handoff) if turn.HasField("handoff") else None,
            ),
            parts=tuple(parse_decision(p) for p in response.parts),
            policy_version=response.policy_version,
            scope_version=response.scope_version,
            degraded=response.degraded,
            model_id=response.model_id if response.HasField("model_id") else None,
            prompt_version=response.prompt_version if response.HasField("prompt_version") else None,
        )

    async def close(self) -> None:
        await self._channel.close()


def parse_decision(part: pb2.QueryDecision) -> QueryDecision:
    """One routing decision; ms-orchestrator returns the same message."""
    action = ACTIONS.get(part.action)
    if action is None:  # ACTION_UNSPECIFIED or a value newer than this client: the use case hands off
        raise DependencyUnavailableError("The planner returned an unknown action.")
    return QueryDecision(
        question_id=part.question_id,
        action=action,
        tier=_name(pb2.Tier, "TIER_", part.tier),
        topic=part.topic,
        reasons=tuple(part.reasons),
        plan=PLANS.get(part.plan, Plan.NONE),
        search_queries=tuple(part.search_queries),
        faq_id=part.faq_id if part.HasField("faq_id") else None,
        handoff=parse_handoff(part.handoff) if part.HasField("handoff") else None,
    )


def parse_handoff(handoff: pb2.Handoff) -> Handoff:
    priority = _name(pb2.Priority, "PRIORITY_", handoff.priority)
    return Handoff(
        reasons=tuple(handoff.reasons),
        priority="normal" if priority == "unspecified" else priority,
        queue=handoff.queue,
    )


def user_context(user: UserContext) -> pb2.UserContext:
    return pb2.UserContext(user_id=user.user_id, tenant=user.tenant, roles=list(user.roles), groups=list(user.groups))


def conversation_state(state: ConversationState) -> pb2.ConversationState:
    return pb2.ConversationState(
        case_open=state.case_open,
        clarifications_asked=state.clarifications_asked,
        refused_before=state.refused_before,
    )
