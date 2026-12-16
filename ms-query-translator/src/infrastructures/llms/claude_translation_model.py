"""TranslationModelPort adapter: Claude Haiku 5.5 on Amazon Bedrock, with one strict tool."""

from __future__ import annotations

from typing import Any

import anthropic
from anthropic.lib.bedrock import AsyncAnthropicBedrockMantle

from src.applications.errors import TranslationModelError
from src.applications.ports import LabeledQuery, TranslationModelRequest, TranslationModelResponse
from src.domains import QueryLabel

SUBMIT_QUERIES_TOOL: dict[str, Any] = {
    "name": "submit_queries",
    "description": "Submit the simple, standalone queries found in the user's message, each with one label.",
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
                        "language": {"type": "string", "description": "ISO 639-1 code of the query's language."},
                    },
                    "required": ["query", "label", "language"],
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
                system=request.system_prompt,
                tools=[SUBMIT_QUERIES_TOOL],
                # Steer with the prompt; strict keeps the tool input valid against the schema.
                tool_choice={"type": "auto"},
                output_config={"effort": self._effort},
                messages=[{"role": "user", "content": self._user_content(request)}],
            )
        except anthropic.APIError as exc:
            raise TranslationModelError("Bedrock call failed.", cause=exc) from exc

        if response.stop_reason == "refusal":
            raise TranslationModelError("The model declined the message.")
        for block in response.content:
            if block.type == "tool_use" and block.name == SUBMIT_QUERIES_TOOL["name"]:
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
        # TODO: validate against the schema again (defensive) and raise TranslationModelError if invalid.
        return tuple(
            LabeledQuery(query=item["query"], label=QueryLabel(item["label"]), language=item.get("language"))
            for item in tool_input.get("queries", [])
        )
