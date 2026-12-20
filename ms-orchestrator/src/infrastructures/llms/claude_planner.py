"""PlannerPort adapter for the single strategy: Claude Haiku 5.5 on Amazon Bedrock, one call, one strict tool."""

from __future__ import annotations

import logging
from typing import Any

import anthropic
from anthropic.lib.bedrock import AsyncAnthropicBedrockMantle

from src.applications.errors import PlannerError
from src.applications.ports import PlanningRequest, PlanningResult, ProposedPart
from src.domains import PROPOSABLE_ACTIONS, REASONS, Action, Plan, ProposedSignal, QueryLabel, SignalType, Strength

logger = logging.getLogger(__name__)

TOOL_NAME = "submit_turn_plan"

# Static on purpose: topics and FAQ ids are free strings that code checks, so the schema is the same
# for every request and every scope or FAQ version. A schema built per request would break the cache.
PLAN_TOOL: dict[str, Any] = {
    "name": TOOL_NAME,
    "description": "Submit the simple questions of the message, each with its labels and decision.",
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "questions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "One standalone simple question."},
                        "label": {"type": "string", "enum": [label.value for label in QueryLabel]},
                        "topic": {"type": "string", "description": "A topic id of the scope, or other."},
                        "faq_ref": {"type": "string", "description": "An FAQ id such as F003, or empty."},
                        "language": {"type": "string", "description": "ISO 639-1 code, such as en."},
                        "action": {"type": "string", "enum": [action.value for action in PROPOSABLE_ACTIONS]},
                        "reason": {"type": "string", "enum": list(REASONS)},
                        "signals": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "type": {"type": "string", "enum": [s.value for s in SignalType]},
                                    "strength": {"type": "string", "enum": [s.value for s in Strength]},
                                    "quote": {"type": "string", "description": "Exact words of the message."},
                                },
                                "required": ["type", "strength", "quote"],
                                "additionalProperties": False,
                            },
                        },
                        "plan": {"type": "string", "enum": [plan.value for plan in Plan]},
                        "search_queries": {"type": "array", "items": {"type": "string"}},
                    },
                    "required": [
                        "query",
                        "label",
                        "topic",
                        "faq_ref",
                        "language",
                        "action",
                        "reason",
                        "signals",
                        "plan",
                        "search_queries",
                    ],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["questions"],
        "additionalProperties": False,
    },
}


def parse_plan(tool_input: Any) -> tuple[ProposedPart, ...]:
    """Questions of a submit_turn_plan call that match the schema.

    A bad item is dropped; when none is left, the use case hands the turn off.
    """
    parts: list[ProposedPart] = []
    for item in tool_input.get("questions", []) if isinstance(tool_input, dict) else []:
        try:
            parts.append(
                ProposedPart(
                    query=str(item["query"]),
                    label=QueryLabel(item["label"]),
                    topic=str(item["topic"]),
                    faq_ref=str(item["faq_ref"]).strip() or None,
                    language=str(item["language"]).strip() or None,
                    action=Action(item["action"]),
                    reason=str(item["reason"]),
                    signals=tuple(
                        ProposedSignal(SignalType(s["type"]), Strength(s["strength"]), str(s["quote"]))
                        for s in item["signals"]
                    ),
                    plan=Plan(item["plan"]),
                    search_queries=tuple(str(q) for q in item["search_queries"]),
                )
            )
        except (KeyError, TypeError, ValueError):
            logger.warning("Dropped a planned question that does not match the schema", exc_info=True)
    return tuple(parts)


class ClaudePlanner:
    def __init__(
        self,
        client: AsyncAnthropicBedrockMantle,
        *,
        model_id: str,
        effort: str,
        thinking_display: str,
        max_tokens: int,
    ) -> None:
        # TODO: the SDK's client-side refusal fallback middleware: server-side `fallbacks` is not
        # available on Bedrock. Until then a refusal hands the turn to a person, which is safe.
        self._client = client
        self._model_id = model_id
        self._effort = effort
        self._thinking_display = thinking_display
        self._max_tokens = max_tokens

    @property
    def model_id(self) -> str:
        return self._model_id

    @property
    def lookup_rounds(self) -> int:
        return 0  # one call: request.tools is never used

    async def plan(self, request: PlanningRequest) -> PlanningResult:
        try:
            response = await self._client.messages.create(
                model=self._model_id,
                max_tokens=self._max_tokens,
                system=[{"type": "text", "text": request.system_prompt, "cache_control": {"type": "ephemeral"}}],
                tools=[PLAN_TOOL],
                # A forced tool_choice would skip thinking: keep auto, the prompt asks for the tool.
                tool_choice={"type": "auto"},
                # "summarized" returns a readable summary of the reasoning, which is logged.
                thinking={"type": "adaptive", "display": self._thinking_display},
                output_config={"effort": self._effort},
                messages=[{"role": "user", "content": request.user_content}],
            )
        except anthropic.APIError as exc:  # includes timeouts
            raise PlannerError("Planning model call failed.", cause=exc) from exc

        if response.stop_reason == "refusal":
            raise PlannerError("The planning model declined.")
        if response.stop_reason == "max_tokens":
            raise PlannerError("The planning model ran out of tokens before its tool call.")
        summary = "\n".join(block.thinking for block in response.content if block.type == "thinking" and block.thinking)
        for block in response.content:
            if block.type == "tool_use" and block.name == TOOL_NAME:
                return PlanningResult(parts=parse_plan(block.input), summary=summary)
        raise PlannerError(f"No {TOOL_NAME} call in the response.")
