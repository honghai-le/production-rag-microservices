from __future__ import annotations

from src.applications.dtos import CheckAnswerRequest, CheckAnswerResponse
from src.applications.errors import JudgeUnavailableError
from src.applications.ports import JudgePort, MetricsSinkPort
from src.domains import SentenceVerdict, split_sentences

PASSING = {SentenceVerdict.SUPPORTED, SentenceVerdict.NO_CLAIM}


class CheckAnswerUseCase:
    """Support check over the whole answer. Fails closed: no verdict means not verified."""

    def __init__(self, judge: JudgePort, metrics_sink: MetricsSinkPort) -> None:
        self._judge = judge
        self._metrics = metrics_sink

    async def execute(self, request: CheckAnswerRequest) -> CheckAnswerResponse:
        sentences = split_sentences(request.answer)
        try:
            judgements = await self._judge.judge_support(sentences, request.passages)
        except JudgeUnavailableError:
            await self._metrics.put({"judge_unavailable": 1.0}, properties={"interaction_id": request.interaction_id})
            return CheckAnswerResponse(supported=False, sentences=(), judge_model=self._judge.model_id)

        supported = all(j.verdict in PASSING for j in judgements)
        await self._metrics.put(
            {"answer_supported": float(supported)}, properties={"interaction_id": request.interaction_id}
        )
        return CheckAnswerResponse(supported=supported, sentences=tuple(judgements), judge_model=self._judge.model_id)
