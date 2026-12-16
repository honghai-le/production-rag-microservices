from __future__ import annotations

from typing import Any

from rag.routing.v1 import routing_pb2, routing_pb2_grpc

from src.applications.dtos import RouteQueriesRequest
from src.domains import LabeledQuery, RoutingDecision, UserContext
from src.presenters.grpc.dependencies import ServerState, get_route_queries_use_case
from src.presenters.grpc.error_mapping import map_errors


def _to_app_request(request: routing_pb2.RouteRequest) -> RouteQueriesRequest:
    user = UserContext(
        user_id=request.user.user_id,
        tenant=request.user.tenant,
        roles=tuple(request.user.roles),
        groups=tuple(request.user.groups),
    )
    queries = tuple(
        LabeledQuery(query=q.query, label=q.label, language=q.language if q.HasField("language") else None)
        for q in request.queries
    )
    return RouteQueriesRequest(interaction_id=request.interaction_id, user=user, queries=queries)


def _to_proto(decision: RoutingDecision) -> routing_pb2.RoutingDecision:
    return routing_pb2.RoutingDecision(
        query=decision.query,
        label=decision.label,
        scenario=routing_pb2.Scenario.Value(f"SCENARIO_{decision.scenario.value.upper()}"),
        reason_code=decision.reason_code,
        fixed_answer=decision.fixed_answer,
    )


class RoutingServicer(routing_pb2_grpc.RoutingServiceServicer):  # type: ignore[misc]
    def __init__(self, state: ServerState) -> None:
        self._state = state

    @map_errors
    async def Route(self, request: routing_pb2.RouteRequest, context: Any) -> routing_pb2.RouteResponse:  # noqa: N802
        use_case = get_route_queries_use_case(self._state)
        response = await use_case.execute(_to_app_request(request))
        return routing_pb2.RouteResponse(
            decisions=[_to_proto(d) for d in response.decisions],
            policy_version=response.policy_version,
        )
