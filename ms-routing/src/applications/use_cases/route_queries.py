from __future__ import annotations

import asyncio
import logging
import random
from collections.abc import Callable, Sequence

from src.applications.dtos import RouteQueriesRequest, RouteQueriesResponse
from src.applications.errors import ConfigUnavailableError, InvalidInputError, ReasonerError
from src.applications.ports import PolicySourcePort, ReasonerPort, ReasoningRequest, ReasoningResult, ScopeSourcePort
from src.domains import (
    FirstPass,
    Policy,
    Query,
    QueryDecision,
    Scope,
    checked_decision,
    degraded,
    first_pass,
    merge_turn,
)
from src.domains.prompts import PROMPT_VERSION, build_system_prompt, render_user_content

logger = logging.getLogger(__name__)

MAX_QUERIES = 10


class RouteQueriesUseCase:
    """Labels for every query of a turn, and one decision for the turn. Nothing else.

    Tier 1 (rules) decides every query. Queries it flags go to tier 2 (reasoning), whose proposals
    code checks before they replace the rules' decision. When tier 2 fails, the rules' decision
    stands, marked DEGRADED. A sample of the rest also goes to tier 2 in the background, to measure
    how often the rules and the reasoning tier disagree; that audit never changes an answer.
    """

    def __init__(
        self,
        policy_source: PolicySourcePort,
        scope_source: ScopeSourcePort,
        reasoner: ReasonerPort,
        *,
        history_turns: int,
        audit_sample_rate: float,
        background_tasks: set[asyncio.Task[None]],
        sample: Callable[[], float] = random.random,
    ) -> None:
        self._policy_source = policy_source
        self._scope_source = scope_source
        self._reasoner = reasoner
        self._history_turns = history_turns
        self._audit_sample_rate = audit_sample_rate
        self._background_tasks = background_tasks
        self._sample = sample

    async def execute(self, request: RouteQueriesRequest) -> RouteQueriesResponse:
        self._validate(request)
        policy = await self._policy_source.current()
        scope = await self._scope_source.current()
        if policy is None or scope is None:
            raise ConfigUnavailableError("No routing policy or scope is loaded.")  # fail closed

        message = request.masked_message.strip() or "\n".join(q.query for q in request.queries)
        passes = [
            first_pass(query, policy=policy, scope=scope, state=request.state, message=message)
            for query in request.queries
        ]
        decisions = {p.decision.question_id: p.decision for p in passes}
        flagged = [(q, p.escalate) for q, p in zip(request.queries, passes, strict=True) if not p.final and p.escalate]

        model_id = prompt_version = None
        any_degraded = False
        if flagged:
            model_id, prompt_version = self._reasoner.model_id, PROMPT_VERSION
            result = await self._reason(request, scope, flagged, message)
            proposals = {p.question_id: p for p in result.proposals} if result else {}
            for query, _ in flagged:
                proposal = proposals.get(query.question_id)
                if proposal is None:
                    decisions[query.question_id] = degraded(decisions[query.question_id])
                    any_degraded = True
                else:
                    decisions[query.question_id] = checked_decision(
                        query, proposal, policy=policy, scope=scope, state=request.state, message=message
                    )

        parts = tuple(decisions[query.question_id] for query in request.queries)
        turn = merge_turn(parts, policy=policy, message=message)
        self._start_audit(request, scope, policy, passes, message)
        for part in parts:
            logger.info(
                "routing.decision interaction_id=%s question_id=%s action=%s tier=%s reasons=%s",
                request.interaction_id,
                part.question_id,
                part.action,
                part.tier,
                ",".join(part.reasons),
            )
        return RouteQueriesResponse(
            policy_version=policy.version,
            scope_version=scope.version,
            turn=turn,
            parts=parts,
            model_id=model_id,
            prompt_version=prompt_version,
            degraded=any_degraded,
        )

    async def _reason(
        self,
        request: RouteQueriesRequest,
        scope: Scope,
        flagged: Sequence[tuple[Query, tuple[str, ...]]],
        message: str,
    ) -> ReasoningResult | None:
        reasoning_request = ReasoningRequest(
            system_prompt=build_system_prompt(scope),
            user_content=render_user_content(
                message=message,
                history=request.history[-self._history_turns :],
                state=request.state,
                queries=flagged,
            ),
        )
        try:
            result = await self._reasoner.reason(reasoning_request)
        except ReasonerError:
            logger.warning(
                "Reasoning tier failed, rules decide: interaction_id=%s", request.interaction_id, exc_info=True
            )
            return None
        # The summary may quote the masked message; it goes to the logs only, never to the caller.
        logger.info("routing.reasoning interaction_id=%s summary=%r", request.interaction_id, result.summary)
        return result

    def _start_audit(
        self,
        request: RouteQueriesRequest,
        scope: Scope,
        policy: Policy,
        passes: Sequence[FirstPass],
        message: str,
    ) -> None:
        sampled = [
            (query, p.decision)
            for query, p in zip(request.queries, passes, strict=True)
            if not p.final and not p.escalate and self._sample() < self._audit_sample_rate
        ]
        if not sampled:
            return
        task = asyncio.create_task(self._audit(request, scope, policy, sampled, message))
        self._background_tasks.add(task)
        task.add_done_callback(self._background_tasks.discard)

    async def _audit(
        self,
        request: RouteQueriesRequest,
        scope: Scope,
        policy: Policy,
        sampled: Sequence[tuple[Query, QueryDecision]],
        message: str,
    ) -> None:
        result = await self._reason(request, scope, [(query, ()) for query, _ in sampled], message)
        if result is None:
            return
        proposals = {p.question_id: p for p in result.proposals}
        for query, rules in sampled:
            proposal = proposals.get(query.question_id)
            if proposal is None:
                continue
            reasoned = checked_decision(
                query, proposal, policy=policy, scope=scope, state=request.state, message=message
            )
            logger.info(
                "routing.audit interaction_id=%s question_id=%s rules=%s reasoned=%s agree=%s",
                request.interaction_id,
                query.question_id,
                rules.action,
                reasoned.action,
                rules.action is reasoned.action,
            )

    @staticmethod
    def _validate(request: RouteQueriesRequest) -> None:
        if not 1 <= len(request.queries) <= MAX_QUERIES:
            raise InvalidInputError(f"Send between 1 and {MAX_QUERIES} queries.")
        ids = [query.question_id for query in request.queries]
        if any(not question_id for question_id in ids) or len(set(ids)) != len(ids):
            raise InvalidInputError("Every query needs a unique question_id.")
