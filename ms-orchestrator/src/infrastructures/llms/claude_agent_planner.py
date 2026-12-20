"""PlannerPort adapter for the agent strategy: Claude Sonnet 5.5 on Amazon Bedrock in a bounded tool loop.

The model may check the knowledge base (probe_knowledge) before it submits the plan (submit_turn_plan),
in a loop this code runs and limits:

- At most max_model_calls requests, and one deadline for the whole turn. The reply before the last
  one gets a system message that says to submit, and so does a reply when little time is left.
- tool_choice stays auto: Sonnet 5.5 rejects a forced tool choice. A reply that ends without
  submit_turn_plan gets one reminder; a second one fails the turn.
- The conversation is append-only: each response goes back unchanged, thinking blocks included, and
  system and tools never change during the turn (the API checks that thinking blocks still match).
  The one exception is the documented echo rule after a fallback (see _echo).
- A refusal goes down the client's fallback chain (BetaRefusalFallbackMiddleware, built in the
  presenter's dependencies; server-side fallbacks are not on Bedrock). If it still refuses, or the
  loop fails in any other way, PlannerError: the use case hands the turn to a person.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import Callable, Sequence
from typing import Any

import anthropic
from anthropic import BetaFallbackState
from anthropic.lib.bedrock import AsyncAnthropicBedrockMantle

from src.applications.errors import ApplicationError, PlannerError
from src.applications.ports import PlanningRequest, PlanningResult, PlanningTools
from src.domains import KnowledgeProbe

from .claude_planner import PLAN_TOOL, TOOL_NAME, parse_plan

logger = logging.getLogger(__name__)

PROBE_TOOL_NAME = "probe_knowledge"

# Static, like PLAN_TOOL, so the tools stay byte-identical across calls and turns (cache, thinking).
PROBE_TOOL: dict[str, Any] = {
    "name": PROBE_TOOL_NAME,
    "description": (
        "Check whether the knowledge base covers search queries, for this user's documents only. "
        "Returns, for each query, a coverage verdict (enough, partial or none), the best rerank score "
        "and the titles of the best documents. Never returns document text."
    ),
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "queries": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Short standalone search queries in the user's language, one fact each.",
            }
        },
        "required": ["queries"],
        "additionalProperties": False,
    },
}

# Harness messages. SUBMIT_NOW is a mid-conversation system message (operator authority, after the
# tool results). REMIND_SUBMIT follows a reply that ended without a tool call.
SUBMIT_NOW = "No more lookups for this message. Call submit_turn_plan now, with every question."
REMIND_SUBMIT = "Your reply did not call submit_turn_plan. Call it now, with every question."
MAX_TITLES = 3
MAX_TITLE_CHARS = 120


class ClaudeAgentPlanner:
    def __init__(
        self,
        client: AsyncAnthropicBedrockMantle,
        *,
        model_id: str,
        effort: str,
        thinking_display: str,
        max_tokens: int,
        max_model_calls: int,
        deadline_seconds: float,
        submit_reserve_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if max_model_calls < 2:
            raise ValueError("The agent needs at least 2 model calls: a lookup, then the plan.")
        self._client = client
        self._model_id = model_id
        self._effort = effort
        self._thinking_display = thinking_display
        self._max_tokens = max_tokens
        self._max_calls = max_model_calls
        self._deadline = deadline_seconds
        self._reserve = submit_reserve_seconds
        self._clock = clock

    @property
    def model_id(self) -> str:
        return self._model_id

    @property
    def lookup_rounds(self) -> int:
        """Replies that may check the knowledge base; the last call is for the plan."""
        return self._max_calls - 1

    async def plan(self, request: PlanningRequest) -> PlanningResult:
        try:
            async with asyncio.timeout(self._deadline):
                return await self._loop(request)
        except TimeoutError as exc:
            raise PlannerError(f"No plan within {self._deadline:g} s.", cause=exc) from exc

    async def _loop(self, request: PlanningRequest) -> PlanningResult:
        ends_at = self._clock() + self._deadline
        tools = [PLAN_TOOL, PROBE_TOOL] if request.tools is not None else [PLAN_TOOL]
        system = [{"type": "text", "text": request.system_prompt, "cache_control": {"type": "ephemeral"}}]
        messages: list[dict[str, Any]] = [{"role": "user", "content": request.user_content}]
        summaries: list[str] = []
        probes: list[KnowledgeProbe] = []
        reminded = closed = False

        # One state per turn: after a refusal, the rest of this turn stays on the model that accepted.
        with BetaFallbackState():
            for call in range(1, self._max_calls + 1):
                response = await self._create(system, tools, messages)
                if response.stop_reason == "refusal":
                    raise PlannerError("The planning model and its fallbacks declined.")
                if response.stop_reason == "max_tokens":
                    raise PlannerError("The planning model ran out of tokens before its tool call.")
                content = _echo(response.content)
                if len(content) != len(response.content) or any(b.type == "fallback" for b in content):
                    logger.warning("Planning call %d was served by a fallback model: %s", call, response.model)
                summaries += [b.thinking for b in content if b.type == "thinking" and b.thinking]
                messages.append({"role": "assistant", "content": content})

                calls = [block for block in content if block.type == "tool_use"]
                submit = next((block for block in calls if block.name == TOOL_NAME), None)
                if submit is not None:  # any lookup in the same reply is ignored
                    return PlanningResult(
                        parts=parse_plan(submit.input),
                        summary="\n".join(summaries),
                        probes=tuple(probes),
                        model_calls=call,
                    )
                if call == self._max_calls:
                    break
                if not calls:
                    if reminded:
                        break
                    reminded = True
                    messages.append({"role": "user", "content": [{"type": "text", "text": REMIND_SUBMIT}]})
                    continue

                tools_for_call = None if closed else request.tools
                results = await asyncio.gather(*(self._run(block, tools_for_call, probes) for block in calls))
                messages.append({"role": "user", "content": list(results)})
                if not closed and (call + 1 == self._max_calls or ends_at - self._clock() < self._reserve):
                    closed = True  # later lookups get an error result instead of running
                    messages.append({"role": "system", "content": SUBMIT_NOW})
        raise PlannerError(f"No {TOOL_NAME} call within {self._max_calls} model calls.")

    async def _create(
        self, system: list[dict[str, Any]], tools: list[dict[str, Any]], messages: list[dict[str, Any]]
    ) -> Any:
        try:
            # The beta surface: the refusal fallback middleware handles client.beta.messages only.
            return await self._client.beta.messages.create(
                model=self._model_id,
                max_tokens=self._max_tokens,
                system=system,
                tools=tools,
                tool_choice={"type": "auto"},  # "any" and a named tool are a 400 on Sonnet 5.5
                thinking={"type": "adaptive", "display": self._thinking_display},
                output_config={"effort": self._effort},
                messages=messages,
            )
        except anthropic.APIError as exc:  # includes timeouts
            raise PlannerError("Planning model call failed.", cause=exc) from exc

    @staticmethod
    async def _run(block: Any, tools: PlanningTools | None, probes: list[KnowledgeProbe]) -> dict[str, Any]:
        """One tool_result for one tool_use. Failures go back to the model as errors, never raised."""
        if block.name != PROBE_TOOL_NAME:
            return _error(block.id, f"Unknown tool {block.name}. Call submit_turn_plan.")
        if tools is None:  # lookups not offered, or closed by SUBMIT_NOW
            return _error(block.id, SUBMIT_NOW)
        queries = block.input.get("queries") if isinstance(block.input, dict) else None
        if not isinstance(queries, list):
            return _error(block.id, "queries must be a list of strings.")
        try:
            results = await tools.probe_knowledge([str(query) for query in queries])
        except ApplicationError as exc:
            logger.warning("Knowledge lookup failed: %s", exc.message)
            return _error(block.id, f"The lookup did not run: {exc.message} Plan without it.")
        probes.extend(results)
        return {"type": "tool_result", "tool_use_id": block.id, "content": _render(results)}


def _echo(content: Sequence[Any]) -> list[Any]:
    """The blocks to send back. Unchanged, unless the reply holds a fallback block.

    After a fallback that happened mid-output, the attempt before the last fallback block is dropped
    except its text: thinking and tool_use blocks there (and any block type this code does not know)
    are left out, and the fallback block stays where it is. A refusal before any output leaves the
    fallback block first, so nothing is dropped.
    """
    boundary = max((i for i, block in enumerate(content) if block.type == "fallback"), default=-1)
    return [block for i, block in enumerate(content) if i >= boundary or block.type in ("text", "fallback")]


def _render(results: Sequence[KnowledgeProbe]) -> str:
    return json.dumps(
        [
            {
                "query": probe.query,
                "coverage": probe.coverage.value,
                "best_score": round(probe.best_score, 2),
                "titles": [title[:MAX_TITLE_CHARS] for title in probe.titles[:MAX_TITLES]],
            }
            for probe in results
        ],
        ensure_ascii=False,
    )


def _error(tool_use_id: str, message: str) -> dict[str, Any]:
    return {"type": "tool_result", "tool_use_id": tool_use_id, "content": message, "is_error": True}
