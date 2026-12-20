from __future__ import annotations

import logging
from collections.abc import Callable, Mapping, Sequence
from datetime import date

from src.applications.dtos import PlanTurnRequest, PlanTurnResponse
from src.applications.errors import ApplicationError, ConfigUnavailableError, InvalidInputError, PlannerError
from src.applications.ports import (
    FaqSourcePort,
    FeatureFlagSourcePort,
    KnowledgeProbePort,
    PlannerPort,
    PlanningRequest,
    PlanningResult,
    PolicySourcePort,
    ProposedPart,
    ScopeSourcePort,
)
from src.domains import (
    EMPTY_FAQ,
    OTHER_TOPIC,
    FaqCatalog,
    FaqEntry,
    PlannedPart,
    PlannerStrategy,
    Policy,
    Proposal,
    Query,
    QueryDecision,
    QueryLabel,
    Scope,
    before_model,
    decide_part,
    merge_turn,
    normalize,
    planner_strategy,
    unavailable,
    whole_message,
    with_probe_reason,
)
from src.domains.prompts import build_system_prompt, prompt_version, render_user_content

from .turn_tools import TurnTools

logger = logging.getLogger(__name__)

MAX_MESSAGE_CHARS = 8000


class PlanTurnUseCase:
    """One complex message in; its simple questions, a decision for each, and one for the turn out.

    The planner splits, labels and proposes: in one model call (single strategy), or in a short loop
    where the model may first check the knowledge base (agent strategy, with a knowledge probe). The
    strategy is picked on every turn: by the feature flag when there is one, otherwise the default.
    Code checks every value the planner returns, and the policy's rules decide: they run before the
    model on the whole message, and after it on every part, where they can only make a decision
    stricter. When the model fails, the turn goes to a person.
    """

    def __init__(
        self,
        planners: Mapping[PlannerStrategy, PlannerPort],
        policy_source: PolicySourcePort,
        scope_source: ScopeSourcePort,
        faq_source: FaqSourcePort,
        *,
        default_strategy: PlannerStrategy,
        max_questions: int,
        history_turns: int,
        flag_source: FeatureFlagSourcePort | None = None,
        knowledge_probe: KnowledgeProbePort | None = None,
        max_lookups: int = 0,
        today: Callable[[], date] = date.today,
    ) -> None:
        if default_strategy not in planners:
            raise ValueError(f"No planner for the default strategy {default_strategy}.")
        self._planners = dict(planners)
        self._default_strategy = default_strategy
        self._flag_source = flag_source
        self._policy_source = policy_source
        self._scope_source = scope_source
        self._faq_source = faq_source
        self._max_questions = max_questions
        self._history_turns = history_turns
        self._knowledge_probe = knowledge_probe
        self._max_lookups = max_lookups
        self._today = today

    async def execute(self, request: PlanTurnRequest) -> PlanTurnResponse:
        message = request.masked_message.strip()
        if not 1 <= len(message) <= MAX_MESSAGE_CHARS:
            raise InvalidInputError(f"The message must have 1 to {MAX_MESSAGE_CHARS} characters.")
        policy = await self._policy_source.current()
        scope = await self._scope_source.current()
        if policy is None or scope is None:
            raise ConfigUnavailableError("No routing policy or scope is loaded.")  # fail closed
        # Without an FAQ the plan still works: no question gets an faq_id, so everything is searched.
        faq = await self._faq_source.current() or EMPTY_FAQ

        early = before_model(message, policy=policy)
        if early is not None:  # an emergency stop or a held handoff: no model call
            parts = (PlannedPart(whole_message(message), early),)
            return self._response(request, policy, scope, faq, parts, message=message)

        faq_entries = faq.prompt_entries(self._today())
        strategy = await self._strategy(request.interaction_id)
        planner = self._planners[strategy]
        # Lookups need a planner that uses tools and a probe to answer them; the prompt says which.
        lookup_rounds = planner.lookup_rounds if self._knowledge_probe is not None and self._max_lookups > 0 else 0
        result = await self._plan(request, planner, lookup_rounds, scope, policy, faq_entries, message)
        parts = self._parts(request, result, policy, scope, faq_entries, message) if result else ()
        degraded = not parts
        if degraded:  # fail closed: a person, never a guessed plan
            question = whole_message(message)
            parts = (PlannedPart(question, unavailable(question, policy=policy)),)
        return self._response(
            request,
            policy,
            scope,
            faq,
            parts,
            message=message,
            model_id=planner.model_id,
            prompt_version=prompt_version(lookup_rounds),
            degraded=degraded,
        )

    async def _strategy(self, interaction_id: str) -> PlannerStrategy:
        """The feature flag's strategy, or the default when there is no flag, it is not set or it fails."""
        if self._flag_source is None:
            return self._default_strategy
        try:
            flags = await self._flag_source.current()
        except ApplicationError:
            logger.warning(
                "Feature flags unavailable, planning with %s: interaction_id=%s",
                self._default_strategy,
                interaction_id,
                exc_info=True,
            )
            return self._default_strategy
        strategy = planner_strategy(flags, default=self._default_strategy)
        return strategy if strategy in self._planners else self._default_strategy

    async def _plan(
        self,
        request: PlanTurnRequest,
        planner: PlannerPort,
        lookup_rounds: int,
        scope: Scope,
        policy: Policy,
        faq_entries: Mapping[str, FaqEntry],
        message: str,
    ) -> PlanningResult | None:
        tools = None
        if self._knowledge_probe is not None and lookup_rounds:
            tools = TurnTools(
                self._knowledge_probe,
                user=request.user,
                interaction_id=request.interaction_id,
                # One lookup may carry the queries of every question of the turn.
                max_queries_per_lookup=self._max_questions * policy.max_search_queries,
                max_lookups=self._max_lookups,
            )
        planning_request = PlanningRequest(
            system_prompt=build_system_prompt(
                scope,
                faq_entries,
                max_questions=self._max_questions,
                max_search_queries=policy.max_search_queries,
                lookup_rounds=lookup_rounds,
            ),
            user_content=render_user_content(
                message=message,
                history=request.history[-self._history_turns :],
                state=request.state,
                has_attachments=request.has_attachments,
            ),
            tools=tools,
        )
        try:
            result = await planner.plan(planning_request)
        except PlannerError:
            logger.warning("Planning failed, handing off: interaction_id=%s", request.interaction_id, exc_info=True)
            return None
        # The summary may quote the masked message; it goes to the logs only, never to the caller.
        logger.info(
            "orchestrator.reasoning interaction_id=%s model_id=%s model_calls=%d lookups=%s summary=%r",
            request.interaction_id,
            planner.model_id,
            result.model_calls,
            ",".join(f"{probe.coverage}" for probe in result.probes) or "-",
            result.summary,
        )
        return result

    def _parts(
        self,
        request: PlanTurnRequest,
        result: PlanningResult,
        policy: Policy,
        scope: Scope,
        faq_entries: Mapping[str, FaqEntry],
        message: str,
    ) -> tuple[PlannedPart, ...]:
        parts: list[PlannedPart] = []
        seen: set[str] = set()
        for proposed in result.parts:
            text = proposed.query.strip()
            if not text or normalize(text) in seen:
                continue
            if len(parts) == self._max_questions:
                logger.warning("More questions than MAX_QUESTIONS, rest dropped: interaction_id=%s",
                               request.interaction_id)
                break
            seen.add(normalize(text))
            question = self._question(f"q{len(parts) + 1}", text, proposed, scope, faq_entries, request.interaction_id)
            proposal = Proposal(
                question_id=question.question_id,
                action=proposed.action,
                reason=proposed.reason,
                topic=question.topic,
                signals=proposed.signals,
                plan=proposed.plan,
                search_queries=proposed.search_queries,
            )
            decision = decide_part(
                question, proposal, policy=policy, scope=scope, state=request.state, message=message
            )
            parts.append(PlannedPart(question, with_probe_reason(decision, result.probes)))
        return tuple(parts)

    @staticmethod
    def _question(
        question_id: str,
        text: str,
        proposed: ProposedPart,
        scope: Scope,
        faq_entries: Mapping[str, FaqEntry],
        interaction_id: str,
    ) -> Query:
        topic = proposed.topic
        if topic not in scope.topic_ids():
            logger.warning("Unknown topic %r, using other: interaction_id=%s", topic, interaction_id)
            topic = OTHER_TOPIC

        faq_id = faq_question = None
        if proposed.faq_ref:
            entry = faq_entries.get(proposed.faq_ref)
            if entry is None:
                logger.warning("Unknown FAQ id %r dropped: interaction_id=%s", proposed.faq_ref, interaction_id)
            elif proposed.label is not QueryLabel.KNOWLEDGE_QUESTION:
                # An FAQ answers questions only; on any other label the match is a model mistake.
                logger.warning("FAQ id on a %s question dropped: interaction_id=%s", proposed.label, interaction_id)
            else:
                faq_id, faq_question = entry.entry_id, entry.question
        return Query(
            question_id=question_id,
            query=text,
            label=proposed.label.value,
            topic=topic,
            faq_id=faq_id,
            faq_question=faq_question,
            language=proposed.language,
        )

    @staticmethod
    def _response(
        request: PlanTurnRequest,
        policy: Policy,
        scope: Scope,
        faq: FaqCatalog,
        parts: Sequence[PlannedPart],
        *,
        message: str,
        model_id: str | None = None,
        prompt_version: str | None = None,
        degraded: bool = False,
    ) -> PlanTurnResponse:
        decisions: list[QueryDecision] = [part.decision for part in parts]
        turn = merge_turn(decisions, policy=policy, message=message)
        for decision in decisions:
            logger.info(
                "orchestrator.decision interaction_id=%s question_id=%s action=%s tier=%s reasons=%s",
                request.interaction_id,
                decision.question_id,
                decision.action,
                decision.tier,
                ",".join(decision.reasons),
            )
        return PlanTurnResponse(
            policy_version=policy.version,
            scope_version=scope.version,
            faq_version=faq.version,
            turn=turn,
            parts=tuple(parts),
            model_id=model_id,
            prompt_version=prompt_version,
            degraded=degraded,
        )
