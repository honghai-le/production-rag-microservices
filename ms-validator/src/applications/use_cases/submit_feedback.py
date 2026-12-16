from __future__ import annotations

from src.applications.dtos import SubmitFeedbackRequest
from src.applications.ports import MetricsSinkPort, ReviewQueuePort


class SubmitFeedbackUseCase:
    def __init__(self, review_queue: ReviewQueuePort, metrics_sink: MetricsSinkPort) -> None:
        self._review_queue = review_queue
        self._metrics = metrics_sink

    async def execute(self, request: SubmitFeedbackRequest) -> None:
        await self._metrics.put(
            {"feedback_down": float(request.rating == "down")}, properties={"interaction_id": request.interaction_id}
        )
        if request.rating == "down":
            await self._review_queue.submit(request.interaction_id, reason="thumbs_down")
