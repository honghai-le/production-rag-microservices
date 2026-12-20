"""Use case: one message in, a stream of events out. This is the whole serving flow.

Steps are numbered as in the README. ms-routing (or ms-orchestrator) only labels each query; this
use case does the work for every label. Every path ends with a done event.

Two planner modes, same decisions afterwards:
- split: ms-query-translator, a speculative search, then ms-routing (steps 4 to 6).
- orchestrator: one ms-orchestrator call returns the queries and the decisions. Nothing is searched
  ahead, because the queries only arrive with the decisions.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import AsyncIterator, Callable, Coroutine, Mapping, Sequence
from dataclasses import asdict, dataclass, field, replace
from typing import Any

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
    AnswerRecord,
    CaseIntakePort,
    ConversationStorePort,
    EventLogPort,
    GuardrailPort,
    HandoffRequest,
    OrchestratorPort,
    PlanInput,
    QueryTranslatorPort,
    RetrieverPort,
    RouteInput,
    RouterPort,
    RoutingResult,
    ValidatorPort,
)
from src.domains import (
    Action,
    ConversationState,
    Evidence,
    EventType,
    Handoff,
    QueryDecision,
    SentenceBuffer,
    SimpleQuery,
    StreamEvent,
    Turn,
    UserContext,
)
from src.domains.prompts import (
    CHITCHAT_TEXT,
    CLARIFY_TEXT,
    HANDOFF_TEXT,
    HELD_TEXT,
    NOT_ENOUGH_EVIDENCE_TEXT,
    OUT_OF_SCOPE_TEXT,
    PROMPT_VERSION,
    REFUSAL_TEXT,
    ROUTING_UNAVAILABLE_TEXT,
    STOPPED_TEXT,
)

logger = logging.getLogger(__name__)

# Fixed replies by action. SEARCH and ANSWER_FAQ have their own paths; HANDOFF is one event per turn.
FIXED_REPLIES = {
    Action.CLARIFY: CLARIFY_TEXT,
    Action.CHITCHAT: CHITCHAT_TEXT,
    Action.REFUSE: OUT_OF_SCOPE_TEXT,
    Action.STOPPED: STOPPED_TEXT,
}


@dataclass
class _Draft:
    """One streamed answer as sent so far (masked)."""

    sentences: list[str] = field(default_factory=list)
    cited: set[int] = field(default_factory=set)
    stopped: bool = False  # a check failed, the model refused or the user cancelled


@dataclass
class _Outcome:
    """What the turn did, for the conversation state and the answer record."""

    texts: list[str] = field(default_factory=list)
    chunk_ids: list[str] = field(default_factory=list)
    faq_ids: list[str] = field(default_factory=list)
    verified: list[bool] = field(default_factory=list)
    index_version: str | None = None
    answered: bool = False  # an FAQ answer or a supported search answer was sent
    clarified: bool = False
    refused: bool = False
    handoff_id: str | None = None
    cancelled: bool = False


class _Speculative:
    """Searches started before ms-routing answers, for the queries it most likely sends to search.

    The routing tiers usually return SEARCH with the translator's query unchanged; then the evidence
    is ready when the decision arrives. Any other decision discards the search. The access filter
    applies to these searches too, and nothing reaches the user unless the decision is SEARCH.
    """

    def __init__(self) -> None:
        self._tasks: dict[str, tuple[tuple[str, ...], asyncio.Task[Evidence]]] = {}

    def start(self, question_id: str, queries: tuple[str, ...], search: Coroutine[Any, Any, Evidence]) -> None:
        self._tasks[question_id] = (queries, asyncio.create_task(search))

    async def take(self, question_id: str, queries: tuple[str, ...]) -> Evidence | None:
        entry = self._tasks.pop(question_id, None)
        if entry is None:
            return None
        started_for, task = entry
        if started_for != queries:
            self._discard(task)
            return None
        try:
            return await task
        except DependencyUnavailableError:
            return None  # the real search runs next, with its own retries

    def cancel_all(self) -> None:
        for _, task in self._tasks.values():
            self._discard(task)
        self._tasks.clear()

    @staticmethod
    def _discard(task: asyncio.Task[Evidence]) -> None:
        if task.done():
            if not task.cancelled():
                task.exception()  # mark a failure as seen, so asyncio does not warn about it
        else:
            task.cancel()


class ChatUseCase:
    def __init__(
        self,
        *,
        guardrail: GuardrailPort,
        translator: QueryTranslatorPort | None,
        router: RouterPort | None,
        retriever: RetrieverPort,
        answer_model: AnswerModelPort,
        validator: ValidatorPort,
        case_intake: CaseIntakePort,
        conversation_store: ConversationStorePort,
        event_log: EventLogPort,
        answer_cache: AnswerCachePort,
        history_turns: int,
        retrieve_top_n: int,
        routing_timeout_seconds: float,
        speculative_search: bool,
        default_queue: str,
        orchestrator: OrchestratorPort | None = None,
        orchestrator_timeout_seconds: float = 15.0,
        new_id: Callable[[], str] = lambda: uuid.uuid4().hex,
    ) -> None:
        if orchestrator is None and (translator is None or router is None):
            raise ValueError("Give an orchestrator, or a translator and a router.")
        self._guardrail = guardrail
        self._translator = translator
        self._router = router
        self._retriever = retriever
        self._model = answer_model
        self._validator = validator
        self._case_intake = case_intake
        self._store = conversation_store
        self._event_log = event_log
        self._cache = answer_cache
        self._history_turns = history_turns
        self._top_n = retrieve_top_n
        self._routing_timeout = routing_timeout_seconds
        self._speculative_search = speculative_search
        self._default_queue = default_queue
        self._orchestrator = orchestrator
        self._orchestrator_timeout = orchestrator_timeout_seconds
        self._new_id = new_id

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
        done = StreamEvent(EventType.DONE, {"interaction_id": request.interaction_id})
        yield await self._logged(request.interaction_id, done)

    async def _logged(self, interaction_id: str, event: StreamEvent) -> StreamEvent:
        seq = await self._event_log.append(interaction_id, event)
        return replace(event, seq=seq)

    async def _answer(self, request: ChatRequest) -> AsyncIterator[StreamEvent]:
        interaction_id = request.interaction_id

        yield StreamEvent(EventType.STATUS, {"stage": "checking"})
        checked = await self._guardrail.check_input(request.message, interaction_id=interaction_id)  # 2
        if not checked.allowed or checked.masked_text is None:
            yield _answer_event(None, Action.REFUSE, REFUSAL_TEXT)
            return
        masked = checked.masked_text
        await self._store.save_masked_question(interaction_id, masked)

        # 3. Answer cache, fails open (a cache error is a miss).
        # TODO: key = hash(masked message, access scope, index version, prompt, policy and FAQ versions).

        yield StreamEvent(EventType.STATUS, {"stage": "understanding"})
        history, state = await asyncio.gather(
            self._store.recent_turns(request.conversation_id, limit=self._history_turns),
            self._store.conversation_state(request.conversation_id),
        )
        speculative = _Speculative()
        outcome = _Outcome()
        try:
            if self._orchestrator is not None:  # 4-6 in one call
                queries, routing = await self._plan(request, masked, history, state)
            else:
                queries = await self._translate(request, masked, history)  # 4
                self._search_ahead(request, queries, speculative)  # 5
                routing = await self._route(request, masked, queries, history, state)  # 6
            if routing is None:  # fail closed: a person, never a guessed route
                unavailable = self._fallback_handoff("routing_unavailable")
                yield await self._hand_off(request, masked, unavailable, outcome, text=ROUTING_UNAVAILABLE_TEXT)
            else:
                async for event in self._run_turn(request, masked, history, queries, routing, speculative, outcome):
                    yield event
        finally:
            speculative.cancel_all()

        await self._store.save_conversation_state(request.conversation_id, _next_state(state, outcome))  # 10
        await self._store.save_answer(  # 11
            interaction_id,
            AnswerRecord(
                answer_masked=" ".join(outcome.texts),
                actions=tuple(p.action.value for p in routing.parts) if routing else (Action.HANDOFF.value,),
                chunk_ids=tuple(outcome.chunk_ids),
                verified=all(outcome.verified) if outcome.verified else None,
                model=self._model.model_id if outcome.verified else None,
                prompt_version=PROMPT_VERSION,
                index_version=outcome.index_version,
                policy_version=routing.policy_version if routing else None,
                faq_ids=tuple(outcome.faq_ids),
                handoff_id=outcome.handoff_id,
            ),
        )
        # TODO: cache the turn's events only when every streamed answer was verified and nothing was handed off.

    async def _translate(self, request: ChatRequest, masked: str, history: Sequence[Turn]) -> tuple[SimpleQuery, ...]:
        assert self._translator is not None  # split mode
        translation = await self._translator.translate(
            masked, history, has_attachments=bool(request.attachment_ids), interaction_id=request.interaction_id
        )
        await self._checkpoint(request.interaction_id, "translated", asdict(translation))
        return translation.queries

    def _search_ahead(self, request: ChatRequest, queries: Sequence[SimpleQuery], speculative: _Speculative) -> None:
        if not self._speculative_search:
            return
        for query in queries:
            if query.label == "knowledge_question" and query.faq_id is None:
                searched = (query.query,)
                search = self._retrieve(searched, request.user, request.interaction_id)
                speculative.start(query.question_id, searched, search)

    async def _plan(
        self, request: ChatRequest, masked: str, history: Sequence[Turn], state: ConversationState
    ) -> tuple[tuple[SimpleQuery, ...], RoutingResult | None]:
        """The queries and their decisions from ms-orchestrator, or no decision when it failed.

        No route is ever guessed here: no decision sends the turn to a person. ms-orchestrator itself
        degrades to a handoff when its model fails, so this only happens when the call fails.
        """
        assert self._orchestrator is not None  # orchestrator mode
        plan_input = PlanInput(
            interaction_id=request.interaction_id,
            user=request.user,
            masked_message=masked,
            history=history,
            state=state,
            has_attachments=bool(request.attachment_ids),
        )
        try:
            plan = await asyncio.wait_for(self._orchestrator.plan_turn(plan_input), timeout=self._orchestrator_timeout)
        except (DependencyUnavailableError, TimeoutError):
            logger.warning("Planning failed, handing off: interaction_id=%s", request.interaction_id, exc_info=True)
            return (), None
        if not plan.queries or [p.question_id for p in plan.routing.parts] != [q.question_id for q in plan.queries]:
            logger.error("The plan does not match its queries, handing off: interaction_id=%s", request.interaction_id)
            return (), None
        await self._checkpoint(request.interaction_id, "planned", asdict(plan))
        return plan.queries, plan.routing

    async def _route(
        self,
        request: ChatRequest,
        masked: str,
        queries: Sequence[SimpleQuery],
        history: Sequence[Turn],
        state: ConversationState,
    ) -> RoutingResult | None:
        """The routing decision, or None when ms-routing failed or answered for the wrong queries.

        No route is ever guessed here: None sends the turn to a person.
        """
        assert self._router is not None  # split mode
        route_input = RouteInput(
            interaction_id=request.interaction_id,
            user=request.user,
            masked_message=masked,
            queries=queries,
            history=history,
            state=state,
        )
        try:
            # Above ms-routing's own reasoning timeout, so a slow reasoning call degrades there first.
            routing = await asyncio.wait_for(self._router.route(route_input), timeout=self._routing_timeout)
        except (DependencyUnavailableError, TimeoutError):
            logger.warning("Routing failed, handing off: interaction_id=%s", request.interaction_id, exc_info=True)
            return None
        if [p.question_id for p in routing.parts] != [q.question_id for q in queries]:
            logger.error("Routing answered for other queries, handing off: interaction_id=%s", request.interaction_id)
            return None
        await self._checkpoint(request.interaction_id, "routed", asdict(routing))
        return routing

    async def _run_turn(
        self,
        request: ChatRequest,
        masked: str,
        history: Sequence[Turn],
        queries: Sequence[SimpleQuery],
        routing: RoutingResult,
        speculative: _Speculative,
        outcome: _Outcome,
    ) -> AsyncIterator[StreamEvent]:
        handoff = routing.turn.handoff or _part_handoff(routing.parts, self._default_queue)
        if routing.turn.hold_answers:  # 7. A person first: nothing of the turn is answered.
            held = handoff or self._fallback_handoff("hold")
            yield await self._hand_off(request, masked, held, outcome, text=HELD_TEXT)
            return

        for query, part in zip(queries, routing.parts, strict=True):  # 8. Each query, in order
            if await self._store.is_cancelled(request.interaction_id):
                outcome.cancelled = True
                return
            async for event in self._run_part(request, history, query, part, speculative, outcome):
                yield event

        if handoff is not None:  # 9. One case for the turn
            yield await self._hand_off(request, masked, handoff, outcome, text=HANDOFF_TEXT)

    async def _run_part(
        self,
        request: ChatRequest,
        history: Sequence[Turn],
        query: SimpleQuery,
        part: QueryDecision,
        speculative: _Speculative,
        outcome: _Outcome,
    ) -> AsyncIterator[StreamEvent]:
        question_id = part.question_id
        if part.action is Action.HANDOFF:
            return  # covered by the turn's handoff event
        if part.action is Action.ANSWER_FAQ and part.faq_id:
            faq = await self._retriever.get_faq_answer(
                part.faq_id, request.user, interaction_id=request.interaction_id
            )
            if faq is not None:
                outcome.texts.append(faq.answer)
                outcome.faq_ids.append(faq.faq_id)
                outcome.answered = True
                yield _answer_event(question_id, Action.ANSWER_FAQ, faq.answer, faq_id=faq.faq_id)
                return
            logger.info("FAQ entry unavailable, searching: faq_id=%s question_id=%s", part.faq_id, question_id)
            part = replace(part, action=Action.SEARCH, search_queries=(query.query,))
        if part.action is Action.SEARCH:
            async for event in self._search_and_answer(request, history, query, part, speculative, outcome):
                yield event
            return

        text = FIXED_REPLIES.get(part.action, CLARIFY_TEXT)
        outcome.texts.append(text)
        outcome.clarified |= part.action is Action.CLARIFY
        outcome.refused |= part.action is Action.REFUSE
        yield _answer_event(question_id, part.action, text)

    async def _search_and_answer(
        self,
        request: ChatRequest,
        history: Sequence[Turn],
        query: SimpleQuery,
        part: QueryDecision,
        speculative: _Speculative,
        outcome: _Outcome,
    ) -> AsyncIterator[StreamEvent]:
        question_id = part.question_id
        searched = part.search_queries or (query.query,)
        yield StreamEvent(EventType.STATUS, {"stage": "searching", "question_id": question_id})
        evidence = await speculative.take(question_id, searched)
        if evidence is None:
            evidence = await self._retrieve(searched, request.user, request.interaction_id)
        outcome.index_version = evidence.index_version

        not_found = [c.query for c in evidence.coverage if not c.sufficient]
        if not evidence.passages or len(not_found) == len(evidence.coverage):  # nothing to answer from: never guess
            outcome.texts.append(NOT_ENOUGH_EVIDENCE_TEXT)
            outcome.clarified = True
            yield _answer_event(question_id, Action.CLARIFY, NOT_ENOUGH_EVIDENCE_TEXT)
            return

        yield StreamEvent(EventType.STATUS, {"stage": "writing", "question_id": question_id})
        draft = _Draft()
        stream = self._stream_checked_answer(request, question_id, query.query, evidence, history, not_found, draft)
        async for event in stream:
            yield event
        if draft.stopped:
            outcome.verified.append(False)
            return

        yield StreamEvent(EventType.STATUS, {"stage": "verifying", "question_id": question_id})
        answer = " ".join(draft.sentences)
        result = await self._validator.check_answer(answer, evidence.passages, interaction_id=request.interaction_id)
        outcome.verified.append(result.supported)
        outcome.chunk_ids.extend(p.chunk_id for p in evidence.passages)
        if result.supported:
            outcome.texts.append(answer)
            outcome.answered = True
            yield StreamEvent(EventType.VERIFIED, {"question_id": question_id, "supported": True})
        else:
            reason = result.reason or "not_supported"
            outcome.texts.append(NOT_ENOUGH_EVIDENCE_TEXT)
            yield StreamEvent(
                EventType.RETRACT,
                {"question_id": question_id, "reason": reason, "replacement": NOT_ENOUGH_EVIDENCE_TEXT},
            )

    async def _retrieve(self, queries: Sequence[str], user: UserContext, interaction_id: str) -> Evidence:
        return await self._retriever.retrieve(queries, user, top_n=self._top_n, interaction_id=interaction_id)

    async def _stream_checked_answer(
        self,
        request: ChatRequest,
        question_id: str,
        question: str,
        evidence: Evidence,
        history: Sequence[Turn],
        not_found: Sequence[str],
        draft: _Draft,
    ) -> AsyncIterator[StreamEvent]:
        """Sentence gate: nothing reaches the user before the output checks pass."""
        buffer = SentenceBuffer()
        try:
            async for chunk in self._model.stream_answer(question, evidence.passages, history, not_found=not_found):
                for sentence in buffer.feed(chunk):
                    for event in await self._gate_sentence(request, question_id, sentence, evidence, draft):
                        yield event
                    if draft.stopped:
                        return  # leaving the loop closes the model stream
            for sentence in buffer.flush():
                for event in await self._gate_sentence(request, question_id, sentence, evidence, draft):
                    yield event
        except AnswerRefusedError:
            draft.stopped = True
            yield StreamEvent(
                EventType.RETRACT, {"question_id": question_id, "reason": "model_refused", "replacement": REFUSAL_TEXT}
            )

    async def _gate_sentence(
        self, request: ChatRequest, question_id: str, sentence: str, evidence: Evidence, draft: _Draft
    ) -> list[StreamEvent]:
        """The events to send for one sentence, each with the question_id.

        Runs the output check (guardrail) and the sentence check (validator) at once with asyncio.gather.
        On a failure: set draft.stopped and return one retract event; nothing of the sentence is sent.
        On success: a citation event the first time each [Sn] appears, then the delta, unmasked last.
        Also stops when the user cancelled (CancelChatUseCase sets the flag).
        """
        # TODO: implement as described; append the masked sentence to draft.sentences.
        raise NotImplementedError

    async def _hand_off(
        self, request: ChatRequest, masked: str, handoff: Handoff, outcome: _Outcome, *, text: str
    ) -> StreamEvent:
        """Record one case for the turn, then tell the user. The case system links it to an open case."""
        handoff_id = f"h_{self._new_id()}"
        await self._case_intake.request_handoff(
            HandoffRequest(
                handoff_id=handoff_id,
                interaction_id=request.interaction_id,
                conversation_id=request.conversation_id,
                user_id=request.user.user_id,
                tenant=request.user.tenant,
                handoff=handoff,
                masked_message=masked,
            )
        )
        outcome.handoff_id = handoff_id
        outcome.texts.append(text)
        logger.info(
            "Handoff requested: handoff_id=%s interaction_id=%s reasons=%s priority=%s queue=%s",
            handoff_id,
            request.interaction_id,
            ",".join(handoff.reasons),
            handoff.priority,
            handoff.queue,
        )
        return StreamEvent(
            EventType.HANDOFF,
            {"handoff_id": handoff_id, "priority": handoff.priority, "queue": handoff.queue, "text": text},
        )

    def _fallback_handoff(self, reason: str) -> Handoff:
        return Handoff(reasons=(reason,), priority="normal", queue=self._default_queue)

    async def _checkpoint(self, interaction_id: str, stage: str, data: Mapping[str, Any]) -> None:
        try:
            await self._store.save_checkpoint(interaction_id, stage, data)
        except DependencyUnavailableError:  # an audit record never stops the answer
            logger.warning("Checkpoint %s not saved: interaction_id=%s", stage, interaction_id, exc_info=True)


def _part_handoff(parts: Sequence[QueryDecision], default_queue: str) -> Handoff | None:
    """The first part's handoff, for a response whose turn carries none (ms-routing always merges them)."""
    handoffs = [p for p in parts if p.action is Action.HANDOFF]
    if not handoffs:
        return None
    return handoffs[0].handoff or Handoff(reasons=("needs_person",), priority="normal", queue=default_queue)


def _next_state(state: ConversationState, outcome: _Outcome) -> ConversationState:
    if outcome.clarified:
        clarifications = state.clarifications_asked + 1
    elif outcome.answered:
        clarifications = 0  # the user got an answer: start counting again
    else:
        clarifications = state.clarifications_asked
    return ConversationState(
        case_open=state.case_open or outcome.handoff_id is not None,
        clarifications_asked=clarifications,
        refused_before=state.refused_before or outcome.refused,
    )


def _answer_event(question_id: str | None, action: Action, text: str, **extra: str) -> StreamEvent:
    return StreamEvent(EventType.ANSWER, {"question_id": question_id, "action": action.value, "text": text, **extra})


def _error(code: str, *, retryable: bool) -> StreamEvent:
    return StreamEvent(EventType.ERROR, {"code": code, "retryable": retryable})
