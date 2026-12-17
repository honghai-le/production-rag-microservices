"""TranslationModelPort adapter: Claude Haiku 5.5 on Amazon Bedrock, with one strict tool."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

import anthropic
from anthropic.lib.bedrock import AsyncAnthropicBedrockMantle

from src.applications.errors import TranslationModelError
from src.applications.ports import LabeledQuery, TranslationModelRequest, TranslationModelResponse
from src.domains import QueryLabel, ReasoningHint

TOOL_NAME = "submit_queries"


@lru_cache(maxsize=8)
def submit_queries_tool(topic_ids: tuple[str, ...], faq_refs: tuple[str, ...]) -> dict[str, Any]:
    """The tool for one scope and FAQ snapshot.

    Topics and FAQ ids are enums, so strict mode can only return values that exist. The schema
    changes only with a new scope or FAQ version, so the prompt cache survives between requests.
    """
    return {
        "name": TOOL_NAME,
        "description": "Submit the simple, standalone queries found in the user's message, each fully labeled.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "queries": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "One standalone query."},
                            "label": {"type": "string", "enum": [label.value for label in QueryLabel]},
                            "topic": {"type": "string", "enum": list(topic_ids)},
                            "faq_ref": {
                                "type": "string",
                                "enum": ["", *faq_refs],
                                "description": "FAQ entry that answers the whole query, or empty.",
                            },
                            "needs_reasoning": {"type": "boolean"},
                            "reasoning_hints": {
                                "type": "array",
                                "items": {"type": "string", "enum": [hint.value for hint in ReasoningHint]},
                            },
                            "language": {"type": "string", "description": "ISO 639-1 code of the query's language."},
                        },
                        "required": [
                            "query",
                            "label",
                            "topic",
                            "faq_ref",
                            "needs_reasoning",
                            "reasoning_hints",
                            "language",
                        ],
                        "additionalProperties": False,
                    },
                }
            },
            "required": ["queries"],
            "additionalProperties": False,
        },
    }


class ClaudeTranslationModel:
    def __init__(self, client: AsyncAnthropicBedrockMantle, *, model_id: str, effort: str, max_tokens: int) -> None:
        self._client = client
        self._model_id = model_id
        self._effort = effort
        self._max_tokens = max_tokens

    @property
    def model_id(self) -> str:
        return self._model_id

    async def translate(self, request: TranslationModelRequest) -> TranslationModelResponse:
        try:
            response = await self._client.messages.create(
                model=self._model_id,
                max_tokens=self._max_tokens,
                # Scope and FAQ make the system prompt long and identical across users: cache it.
                system=[{"type": "text", "text": request.system_prompt, "cache_control": {"type": "ephemeral"}}],
                tools=[submit_queries_tool(request.topic_ids, request.faq_refs)],
                # Steer with the prompt; strict keeps the tool input valid against the schema.
                tool_choice={"type": "auto"},
                output_config={"effort": self._effort},
                messages=[{"role": "user", "content": self._user_content(request)}],
            )
        except anthropic.APIError as exc:
            raise TranslationModelError("Bedrock call failed.", cause=exc) from exc

        if response.stop_reason == "refusal":
            raise TranslationModelError("The model declined the message.")
        if response.stop_reason == "max_tokens":
            raise TranslationModelError("The tool call was cut off by max_tokens.")
        for block in response.content:
            if block.type == "tool_use" and block.name == TOOL_NAME:
                return TranslationModelResponse(queries=self._parse(block.input), model=self._model_id)
        raise TranslationModelError("No submit_queries call in the response.")

    @staticmethod
    def _user_content(request: TranslationModelRequest) -> str:
        conversation = "\n".join(f"{turn.role}: {turn.content}" for turn in request.history)
        attached = "yes" if request.has_attachments else "no"
        return (
            f"<conversation>\n{conversation}\n</conversation>\n"
            f"<message>\n{request.message}\n</message>\n"
            f"Files attached: {attached}"
        )

    @staticmethod
    def _parse(tool_input: Any) -> tuple[LabeledQuery, ...]:
        # Strict mode already matches the schema; this guards against a schema and code mismatch.
        try:
            return tuple(
                LabeledQuery(
                    query=str(item["query"]),
                    label=QueryLabel(item["label"]),
                    topic=str(item["topic"]),
                    needs_reasoning=bool(item["needs_reasoning"]),
                    reasoning_hints=tuple(ReasoningHint(hint) for hint in item["reasoning_hints"]),
                    faq_ref=item["faq_ref"] or None,
                    language=item["language"] or None,
                )
                for item in tool_input["queries"]
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise TranslationModelError("The submit_queries input does not match its schema.", cause=exc) from exc
