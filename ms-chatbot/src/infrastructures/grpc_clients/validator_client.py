"""ValidatorPort over gRPC."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

import grpc
from rag.validator.v1 import validator_pb2 as pb2
from rag.validator.v1 import validator_pb2_grpc as pb2_grpc

from src.applications.errors import DependencyUnavailableError
from src.applications.ports import AnswerCheckResult, SentenceCheckResult
from src.domains import Passage
from src.infrastructures.grpc_clients.channel import create_channel, outgoing_metadata

SERVICE = "rag.validator.v1.ValidatorService"
RATINGS = {"up": pb2.RATING_UP, "down": pb2.RATING_DOWN}


def _passages(passages: Sequence[Passage]) -> list[pb2.Passage]:
    # Numbered as in the answer prompt, so [S1] in a sentence means the same passage here.
    return [pb2.Passage(id=f"S{number}", text=p.text) for number, p in enumerate(passages, start=1)]


class GrpcValidatorClient:
    def __init__(self, target: str, *, timeout: float, check_answer_timeout: float, max_message_bytes: int) -> None:
        self._channel = create_channel(target, service=SERVICE, max_message_bytes=max_message_bytes)
        self._stub = pb2_grpc.ValidatorServiceStub(self._channel)
        self._timeout = timeout
        self._check_answer_timeout = check_answer_timeout  # longer: CheckAnswer calls a judge model

    async def check_sentence(self, sentence: str, passages: Sequence[Passage]) -> SentenceCheckResult:
        request = pb2.CheckSentenceRequest(sentence=sentence, passages=_passages(passages))
        try:
            response = await self._stub.CheckSentence(request, timeout=self._timeout, metadata=outgoing_metadata())
        except grpc.aio.AioRpcError as exc:
            raise _unavailable("CheckSentence", exc) from exc
        return SentenceCheckResult(ok=response.ok, problems=tuple(response.problems))

    async def check_answer(self, answer: str, passages: Sequence[Passage], *, interaction_id: str) -> AnswerCheckResult:
        request = pb2.CheckAnswerRequest(interaction_id=interaction_id, answer=answer, passages=_passages(passages))
        try:
            response = await self._stub.CheckAnswer(
                request, timeout=self._check_answer_timeout, metadata=outgoing_metadata()
            )
        except grpc.aio.AioRpcError as exc:
            raise _unavailable("CheckAnswer", exc) from exc
        # TODO: name the first unsupported sentence in the reason.
        return AnswerCheckResult(supported=response.supported, reason=None if response.supported else "not_supported")

    async def submit_feedback(self, interaction_id: str, *, rating: Literal["up", "down"], comment: str | None) -> None:
        request = pb2.SubmitFeedbackRequest(interaction_id=interaction_id, rating=RATINGS[rating], comment=comment)
        try:
            await self._stub.SubmitFeedback(request, timeout=self._timeout, metadata=outgoing_metadata())
        except grpc.aio.AioRpcError as exc:
            raise _unavailable("SubmitFeedback", exc) from exc

    async def close(self) -> None:
        await self._channel.close()


def _unavailable(method: str, exc: grpc.aio.AioRpcError) -> DependencyUnavailableError:
    return DependencyUnavailableError(f"ms-validator {method} failed.", detail={"status": exc.code().name}, cause=exc)
