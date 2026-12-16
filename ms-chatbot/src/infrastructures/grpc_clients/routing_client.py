"""RouterPort over gRPC."""

from __future__ import annotations

from collections.abc import Sequence

import grpc
from rag.routing.v1 import routing_pb2 as pb2
from rag.routing.v1 import routing_pb2_grpc as pb2_grpc

from src.applications.errors import DependencyUnavailableError
from src.applications.ports import RoutingResult
from src.domains import LabeledQuery, RouteDecision, Scenario, UserContext
from src.infrastructures.grpc_clients.channel import create_channel, outgoing_metadata

SERVICE = "rag.routing.v1.RoutingService"
SCENARIOS = {pb2.Scenario.Value(f"SCENARIO_{s.value.upper()}"): s for s in Scenario}


class GrpcRoutingClient:
    def __init__(self, target: str, *, timeout: float, max_message_bytes: int) -> None:
        self._channel = create_channel(target, service=SERVICE, max_message_bytes=max_message_bytes)
        self._stub = pb2_grpc.RoutingServiceStub(self._channel)
        self._timeout = timeout

    async def route(self, queries: Sequence[LabeledQuery], user: UserContext, *, interaction_id: str) -> RoutingResult:
        request = pb2.RouteRequest(
            interaction_id=interaction_id,
            user=pb2.UserContext(
                user_id=user.user_id, tenant=user.tenant, roles=list(user.roles), groups=list(user.groups)
            ),
            queries=[pb2.LabeledQuery(query=q.query, label=q.label, language=q.language) for q in queries],
        )
        try:
            response = await self._stub.Route(request, timeout=self._timeout, metadata=outgoing_metadata())
        except grpc.aio.AioRpcError as exc:
            raise DependencyUnavailableError(
                "ms-routing Route failed.", detail={"status": exc.code().name}, cause=exc
            ) from exc
        return RoutingResult(
            decisions=tuple(self._decision(d) for d in response.decisions),
            policy_version=response.policy_version,
        )

    @staticmethod
    def _decision(decision: pb2.RoutingDecision) -> RouteDecision:
        scenario = SCENARIOS.get(decision.scenario)
        if scenario is None:  # SCENARIO_UNSPECIFIED or a value newer than this client
            raise DependencyUnavailableError("ms-routing returned an unknown scenario.")
        return RouteDecision(
            query=decision.query,
            label=decision.label,
            scenario=scenario,
            reason_code=decision.reason_code,
            fixed_answer=decision.fixed_answer if decision.HasField("fixed_answer") else None,
        )

    async def close(self) -> None:
        await self._channel.close()
