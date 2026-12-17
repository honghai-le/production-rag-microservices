"""ReasonerPort adapter: Claude Haiku 5.5 on Amazon Bedrock, adaptive thinking, one static strict tool."""

from __future__ import annotations

import logging
from typing import Any

import anthropic
from anthropic.lib.bedrock import AsyncAnthropicBedrockMantle

from src.applications.errors import ReasonerError
from src.applications.ports import ReasoningRequest, ReasoningResult
from src.domains import PROPOSABLE_ACTIONS, REASONS, Action, Plan, Proposal, ProposedSignal, SignalType, Strength

logger = logging.getLogger(__name__)

TOOL_NAME = "submit_routing_decision"

# Static on purpose: a schema that changed per request (say, an enum of this turn's question ids)
# would break the prompt cache. Code checks ids and topics instead.
ROUTING_TOOL: dict[str, Any] = {
    "name": TOOL_NAME,
    "description": "Submit one routing decision for every query you were given.",
    "strict": True,
    "input_schema": {
        "type": "object",
        "properties": {
            "decisions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "question_id": {"type": "string", "description": "The id of the query, such as q1."},
                        "action": {"type": "string", "enum": [action.value for action in PROPOSABLE_ACTIONS]},
                        "reason": {"type": "string", "enum": list(REASONS)},
                        "topic": {"type": "string", "description": "A topic id of the scope, or other."},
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
                    "required": ["question_id", "action", "reason", "topic", "signals", "plan", "search_queries"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["decisions"],
        "additionalProperties": False,
    },
}


class ClaudeReasoner:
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
        # available on Bedrock. Until then a refusal degrades to the rules, which is safe.
        self._client = client
        self._model_id = model_id
        self._effort = effort
        self._thinking_display = thinking_display
        self._max_tokens = max_tokens

    @property
    def model_id(self) -> str:
        return self._model_id

    async def reason(self, request: ReasoningRequest) -> ReasoningResult:
        try:
            response = await self._client.messages.create(
                model=self._model_id,
                max_tokens=self._max_tokens,
                system=[{"type": "text", "text": request.system_prompt, "cache_control": {"type": "ephemeral"}}],
                tools=[ROUTING_TOOL],
                # A forced tool_choice would skip thinking: keep auto, the prompt asks for the tool.
                tool_choice={"type": "auto"},
                # "summarized" returns a readable summary of the reasoning, which is logged.
                thinking={"type": "adaptive", "display": self._thinking_display},
                output_config={"effort": self._effort},
                messages=[{"role": "user", "content": request.user_content}],
            )
        except anthropic.APIError as exc:  # includes timeouts
            raise ReasonerError("Reasoning model call failed.", cause=exc) from exc

        if response.stop_reason == "refusal":
            raise ReasonerError("The reasoning model declined.")
        if response.stop_reason == "max_tokens":
            raise ReasonerError("The reasoning model ran out of tokens before its tool call.")
        summary = "\n".join(block.thinking for block in response.content if block.type == "thinking" and block.thinking)
        for block in response.content:
            if block.type == "tool_use" and block.name == TOOL_NAME:
                return ReasoningResult(proposals=self._parse(block.input), summary=summary)
        raise ReasonerError("No submit_routing_decision call in the response.")

    @staticmethod
    def _parse(tool_input: Any) -> tuple[Proposal, ...]:
        """Proposals that match the schema. A bad item is dropped: that query falls back to the rules."""
        proposals: list[Proposal] = []
        for item in tool_input.get("decisions", []) if isinstance(tool_input, dict) else []:
            try:
                proposals.append(
                    Proposal(
                        question_id=str(item["question_id"]),
                        action=Action(item["action"]),
                        reason=str(item["reason"]),
                        topic=str(item["topic"]),
                        signals=tuple(
                            ProposedSignal(SignalType(s["type"]), Strength(s["strength"]), str(s["quote"]))
                            for s in item["signals"]
                        ),
                        plan=Plan(item["plan"]),
                        search_queries=tuple(str(q) for q in item["search_queries"]),
                    )
                )
            except (KeyError, TypeError, ValueError):
                logger.warning("Dropped a routing decision that does not match the schema", exc_info=True)
        return tuple(proposals)
