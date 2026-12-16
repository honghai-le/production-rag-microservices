"""Use case: one question in, a stream of events out. This is the whole serving flow.

Steps are numbered as in the README. Every path ends with a done event.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field, replace

from src.applications.dtos import ChatRequest
from src.applications.errors import (
    AnswerRefusedError,
    ApplicationError,
    DependencyUnavailableError,
    GuardrailUnavailableError,
    ModelProviderError,
)
from src.applications.ports import (
    AnswerCachePort,
    AnswerModelPort,
    ConversationStorePort,
    EventLogPort,
    GuardrailPort,
    QueryTranslatorPort,
    RouterPort,
    ValidatorPort,
)
from src.applications.use_cases.retrieve_evidence import RetrieveEvidenceUseCase
from src.domains import Evidence, EventType, RouteDecision, Scenario, SentenceBuffer, StreamEvent, Turn
from src.domains.prompts import NOT_ENOUGH_EVIDENCE_TEXT, REFUSAL_TEXT

logger = logging.getLogger(__name__)


@dataclass
class _Draft:
    """The answer as sent so far (masked)."""

    sentences: list[str] = field(default_factory=list)
    cited: set[int] = field(default_factory=set)
    stopped: bool = False  # a check failed, the model refused or the user cancelled


class ChatUseCase:
    def __init__(
        self,
        *,
        guardrail: GuardrailPort,
        translator: QueryTranslatorPort,
        router: RouterPort,
        retriever: RetrieveEvidenceUseCase,
        answer_model: AnswerModelPort,
        validator: ValidatorPort,
        conversation_store: ConversationStorePort,
        event_log: EventLogPort,
        answer_cache: AnswerCachePort,
        history_turns: int,
    ) -> None:
        self._guardrail = guardrail
        self._translator = translator
        self._router = router
        self._retriever = retriever
        self._model = answer_model
        self._validator = validator
        self._store = conversation_store
        self._event_log = event_log
        self._cache = answer_cache
        self._history_turns = history_turns

    async def execute(self, request: ChatRequest) -> AsyncIterator[StreamEvent]:
        """Yield events, each stored first so a reconnecting client can replay it."""
        await self._store.save_question(request.interaction_id, request.conversation_id, request.user)  # 1
        try:
            async for event in self._answer(request):
                yield await self._logged(request.interaction_id, event)
        except GuardrailUnavailableError as exc:
            yield await self._logged(request.interaction_id, _error(exc.code, retryable=True))
        except ApplicationError as exc:
            logger.exception("Chat failed: code=%s interaction_id=%s", exc.code, request.interaction_id)
            retryable = isinstance(exc, DependencyUnavailableError | ModelProviderError)
            yield await self._logged(request.interaction_id, _error(exc.code, retryable=retryable))
        except Exception:
            logger.exception("Chat failed: interaction_id=%s", request.interaction_id)
            yield await self._logged(request.interaction_id, _error("internal_error", retryable=False))
        yield await self._logged(request.interaction_id, StreamEvent(EventType.DONE, {}))

    async def _logged(self, interaction_id: str, event: StreamEvent) -> StreamEvent:
        seq = await self._event_log.append(interaction_id, event)
        return replace(event, seq=seq)

    async def _answer(self, request: ChatRequest) -> AsyncIterator[StreamEvent]:
        interaction_id = request.interaction_id

        yield StreamEvent(EventType.STATUS, {"stage": "checking"})
        checked = await self._guardrail.check_input(request.message, interaction_id=interaction_id)  # 2
        if not checked.allowed or checked.masked_text is None:
            yield StreamEvent(EventType.ANSWER, {"text": REFUSAL_TEXT, "scenario": Scenario.REFUSE.value})
            return
        masked = checked.masked_text
        await self._store.save_masked_question(interaction_id, masked)

        # 3. Answer cache, fails open (a cache error is a miss).
        # TODO: key = hash(masked question, access scope, index version, prompt version); replay the hit.

        yield StreamEvent(EventType.STATUS, {"stage": "understanding"})
        history = await self._store.recent_turns(request.conversation_id, limit=self._history_turns)
        queries = await self._translator.translate(  # 4
            masked, history, has_attachments=bool(request.attachment_ids), interaction_id=interaction_id
        )
        routing = await self._router.route(queries, request.user, interaction_id=interaction_id)  # 5

        rag = [d for d in routing.decisions if d.scenario is Scenario.RAG]
        if not rag:
            yield self._single_answer(routing.decisions)
            return

        yield StreamEvent(EventType.STATUS, {"stage": "searching"})
        evidence = await self._retriever.execute([d.query for d in rag], request.user)  # 6
        if not evidence.sufficient:  # 7
            yield StreamEvent(EventType.ANSWER, {"text": NOT_ENOUGH_EVIDENCE_TEXT, "scenario": Scenario.CLARIFY.value})
            return

        yield StreamEvent(EventType.STATUS, {"stage": "writing"})
        draft = _Draft()
        async for event in self._stream_checked_answer(request, masked, evidence, history, draft):  # 8, 9
            yield event
        if draft.stopped:
            return

        yield StreamEvent(EventType.STATUS, {"stage": "verifying"})
        answer = " ".join(draft.sentences)
        result = await self._validator.check_answer(answer, evidence.passages, interaction_id=interaction_id)  # 10
        if result.supported:
            yield StreamEvent(EventType.VERIFIED, {"supported": True})
        else:
            reason = result.reason or "not_supported"
            yield StreamEvent(EventType.RETRACT, {"reason": reason, "replacement": NOT_ENOUGH_EVIDENCE_TEXT})

        # 11. TODO: save the AnswerRecord (chunks, route, model, prompt and policy versions); cache only if supported.

    async def _stream_checked_answer(
        self,
        request: ChatRequest,
        masked: str,
        evidence: Evidence,
        history: Sequence[Turn],
        draft: _Draft,
    ) -> AsyncIterator[StreamEvent]:
        """Sentence gate: nothing reaches the user before the output checks pass."""
        buffer = SentenceBuffer()
        try:
            async for chunk in self._model.stream_answer(masked, evidence.passages, history):
                for sentence in buffer.feed(chunk):
                    for event in await self._gate_sentence(request, sentence, evidence, draft):
                        yield event
                    if draft.stopped:
                        return  # leaving the loop closes the model stream
            for sentence in buffer.flush():
                for event in await self._gate_sentence(request, sentence, evidence, draft):
                    yield event
        except AnswerRefusedError:
            draft.stopped = True
            yield StreamEvent(EventType.RETRACT, {"reason": "model_refused", "replacement": REFUSAL_TEXT})

    async def _gate_sentence(
        self, request: ChatRequest, sentence: str, evidence: Evidence, draft: _Draft
    ) -> list[StreamEvent]:
        """The events to send for one sentence.

        Runs the output check (guardrail) and the sentence check (validator) at once with asyncio.gather.
        On a failure: set draft.stopped and return one retract event; nothing of the sentence is sent.
        On success: a citation event the first time each [Sn] appears, then the delta, unmasked last.
        Also stops when the user cancelled (CancelChatUseCase sets the flag).
        """
        # TODO: implement as described; append the masked sentence to draft.sentences.
        raise NotImplementedError

    @staticmethod
    def _single_answer(decisions: Sequence[RouteDecision]) -> StreamEvent:
        """No RAG query: one answer event. The safest decision wins:
        handoff > refuse > clarify > fixed_answer > chitchat."""
        # TODO: pick the decision and its text (fixed answers come with the decision).
        raise NotImplementedError


def _error(code: str, *, retryable: bool) -> StreamEvent:
    return StreamEvent(EventType.ERROR, {"code": code, "retryable": retryable})
