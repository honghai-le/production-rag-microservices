from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from rag.validator.v1 import validator_pb2 as pb2
from rag.validator.v1 import validator_pb2_grpc as pb2_grpc

from src.applications.dtos import CheckAnswerRequest, CheckSentenceRequest, SubmitFeedbackRequest
from src.applications.errors import InvalidInputError
from src.domains import Passage, SentenceJudgement
from src.presenters.grpc.dependencies import (
    ServerState,
    get_check_answer_use_case,
    get_check_sentence_use_case,
    get_submit_feedback_use_case,
)
from src.presenters.grpc.error_mapping import map_errors

RATINGS = {pb2.RATING_UP: "up", pb2.RATING_DOWN: "down"}


def _passages(items: Iterable[pb2.Passage]) -> tuple[Passage, ...]:
    return tuple(Passage(passage_id=p.id, text=p.text) for p in items)


def _judgement(judgement: SentenceJudgement) -> pb2.SentenceJudgement:
    return pb2.SentenceJudgement(
        index=judgement.index,
        verdict=pb2.SentenceVerdict.Value(f"SENTENCE_VERDICT_{judgement.verdict.value.upper()}"),
        passage_ids=list(judgement.passage_ids),
    )


class ValidatorServicer(pb2_grpc.ValidatorServiceServicer):  # type: ignore[misc]
    def __init__(self, state: ServerState) -> None:
        self._state = state

    @map_errors
    async def CheckSentence(  # noqa: N802
        self, request: pb2.CheckSentenceRequest, context: Any
    ) -> pb2.CheckSentenceResponse:
        result = await get_check_sentence_use_case(self._state).execute(
            CheckSentenceRequest(sentence=request.sentence, passages=_passages(request.passages))
        )
        return pb2.CheckSentenceResponse(ok=result.ok, problems=list(result.problems))

    @map_errors
    async def CheckAnswer(self, request: pb2.CheckAnswerRequest, context: Any) -> pb2.CheckAnswerResponse:  # noqa: N802
        result = await get_check_answer_use_case(self._state).execute(
            CheckAnswerRequest(
                interaction_id=request.interaction_id, answer=request.answer, passages=_passages(request.passages)
            )
        )
        return pb2.CheckAnswerResponse(
            supported=result.supported,
            sentences=[_judgement(j) for j in result.sentences],
            judge_model=result.judge_model,
        )

    @map_errors
    async def SubmitFeedback(  # noqa: N802
        self, request: pb2.SubmitFeedbackRequest, context: Any
    ) -> pb2.SubmitFeedbackResponse:
        rating = RATINGS.get(request.rating)
        if rating is None:
            raise InvalidInputError("Rating must be RATING_UP or RATING_DOWN.")
        comment = request.comment if request.HasField("comment") else None
        await get_submit_feedback_use_case(self._state).execute(
            SubmitFeedbackRequest(interaction_id=request.interaction_id, rating=rating, comment=comment)
        )
        return pb2.SubmitFeedbackResponse()
