from __future__ import annotations

from dataclasses import dataclass

from anthropic.lib.bedrock import AsyncAnthropicBedrockMantle

from src.applications.use_cases import CheckAnswerUseCase, CheckSentenceUseCase, SubmitFeedbackUseCase
from src.configs.settings import Settings
from src.infrastructures.llms import ClaudeJudge
from src.infrastructures.metrics import CloudWatchEmfSink
from src.infrastructures.queues import SqsReviewQueue


@dataclass
class ServerState:
    """Singletons built once at startup; the gRPC counterpart of FastAPI's app.state."""

    settings: Settings
    claude_client: AsyncAnthropicBedrockMantle
    judge: ClaudeJudge
    metrics_sink: CloudWatchEmfSink
    review_queue: SqsReviewQueue


async def build_state(settings: Settings) -> ServerState:
    claude_client = AsyncAnthropicBedrockMantle(
        aws_region=settings.AWS_REGION,
        max_retries=settings.MAX_RETRIES,
        timeout=settings.JUDGE_TIMEOUT_SECONDS,
    )
    return ServerState(
        settings=settings,
        claude_client=claude_client,
        judge=ClaudeJudge(
            claude_client,
            model_id=settings.JUDGE_MODEL_ID,
            effort=settings.JUDGE_EFFORT,
            max_tokens=settings.JUDGE_MAX_TOKENS,
        ),
        metrics_sink=CloudWatchEmfSink(settings.METRICS_NAMESPACE),
        review_queue=SqsReviewQueue(settings.REVIEW_QUEUE_URL, region=settings.AWS_REGION),
    )


async def close_state(state: ServerState) -> None:
    await state.claude_client.close()


def get_check_sentence_use_case(state: ServerState) -> CheckSentenceUseCase:
    return CheckSentenceUseCase()


def get_check_answer_use_case(state: ServerState) -> CheckAnswerUseCase:
    return CheckAnswerUseCase(judge=state.judge, metrics_sink=state.metrics_sink)


def get_submit_feedback_use_case(state: ServerState) -> SubmitFeedbackUseCase:
    return SubmitFeedbackUseCase(review_queue=state.review_queue, metrics_sink=state.metrics_sink)
