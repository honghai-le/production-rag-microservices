"""OrchestratorPort over gRPC: one call that does the work of the translator and the router."""

from __future__ import annotations

import grpc
from rag.orchestrator.v1 import orchestrator_pb2 as pb2
from rag.orchestrator.v1 import orchestrator_pb2_grpc as pb2_grpc
from rag.query_translator.v1 import query_translator_pb2 as translator_pb2
from rag.routing.v1 import routing_pb2

from src.applications.errors import DependencyUnavailableError
from src.applications.ports import PlanInput, RoutingResult, TurnPlan
from src.domains import SimpleQuery, TurnDecision
from src.infrastructures.grpc_clients.channel import create_channel, outgoing_metadata
from src.infrastructures.grpc_clients.routing_client import (
    conversation_state,
    parse_decision,
    parse_handoff,
    user_context,
)

SERVICE = "rag.orchestrator.v1.OrchestratorService"


def _label(value: int) -> str:
    # QUERY_LABEL_KNOWLEDGE_QUESTION -> "knowledge_question"; "unspecified" on a part decided without the model.
    return translator_pb2.QueryLabel.Name(value).removeprefix("QUERY_LABEL_").lower()


class GrpcOrchestratorClient:
    def __init__(self, target: str, *, timeout: float, max_message_bytes: int) -> None:
        self._channel = create_channel(target, service=SERVICE, max_message_bytes=max_message_bytes)
        self._stub = pb2_grpc.OrchestratorServiceStub(self._channel)
        self._timeout = timeout  # above ms-orchestrator's model timeout

    async def plan_turn(self, request: PlanInput) -> TurnPlan:
        message = pb2.PlanTurnRequest(
            interaction_id=request.interaction_id,
            user=user_context(request.user),
            masked_message=request.masked_message,
            history=[routing_pb2.Turn(role=t.role, content=t.content) for t in request.history],
            state=conversation_state(request.state),
            has_attachments=request.has_attachments,
        )
        try:
            response = await self._stub.PlanTurn(message, timeout=self._timeout, metadata=outgoing_metadata())
        except grpc.aio.AioRpcError as exc:
            raise DependencyUnavailableError(
                "ms-orchestrator PlanTurn failed.", detail={"status": exc.code().name}, cause=exc
            ) from exc
        if not response.parts:
            raise DependencyUnavailableError("ms-orchestrator returned no parts.")
        turn = response.turn
        return TurnPlan(
            queries=tuple(self._query(p.question) for p in response.parts),
            routing=RoutingResult(
                turn=TurnDecision(
                    hold_answers=turn.hold_answers,
                    handoff=parse_handoff(turn.handoff) if turn.HasField("handoff") else None,
                ),
                parts=tuple(parse_decision(p.decision) for p in response.parts),
                policy_version=response.policy_version,
                scope_version=response.scope_version,
                degraded=response.degraded,
                model_id=response.model_id if response.HasField("model_id") else None,
                prompt_version=response.prompt_version if response.HasField("prompt_version") else None,
            ),
            faq_version=response.faq_version,
        )

    @staticmethod
    def _query(q: pb2.Question) -> SimpleQuery:
        return SimpleQuery(
            question_id=q.question_id,
            query=q.query,
            label=_label(q.label),
            topic=q.topic or "other",
            faq_id=q.faq_id if q.HasField("faq_id") else None,
            faq_question=q.faq_question if q.HasField("faq_question") else None,
            language=q.language if q.HasField("language") else None,
        )

    async def close(self) -> None:
        await self._channel.close()
