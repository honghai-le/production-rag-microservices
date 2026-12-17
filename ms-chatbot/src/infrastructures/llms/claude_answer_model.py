"""AnswerModelPort adapter: Claude Opus 5.5 on Amazon Bedrock, streamed with the async client."""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from typing import Any

import anthropic
from anthropic.lib.bedrock import AsyncAnthropicBedrockMantle

from src.applications.errors import AnswerRefusedError, ModelProviderError
from src.domains import Passage, Turn
from src.domains.prompts import ANSWER_SYSTEM_PROMPT, render_not_found, render_passages


class ClaudeAnswerModel:
    def __init__(self, client: AsyncAnthropicBedrockMantle, *, model_id: str, effort: str, max_tokens: int) -> None:
        # TODO: add the SDK's client-side refusal fallback middleware: server-side `fallbacks`
        # is not available on Bedrock.
        self._client = client
        self._model_id = model_id
        self._effort = effort
        self._max_tokens = max_tokens

    @property
    def model_id(self) -> str:
        return self._model_id

    async def stream_answer(
        self,
        question: str,
        passages: Sequence[Passage],
        history: Sequence[Turn],
        *,
        not_found: Sequence[str] = (),
    ) -> AsyncIterator[str]:
        messages: list[dict[str, Any]] = [{"role": t.role, "content": t.content} for t in history]
        content = f"{render_passages(passages)}\n{render_not_found(not_found)}<question>\n{question}\n</question>"
        messages.append({"role": "user", "content": content})
        try:
            async with self._client.messages.stream(
                model=self._model_id,
                max_tokens=self._max_tokens,
                system=ANSWER_SYSTEM_PROMPT,
                messages=messages,
                output_config={"effort": self._effort},
            ) as stream:
                async for text in stream.text_stream:
                    yield text
                final = await stream.get_final_message()
        except anthropic.APIError as exc:
            raise ModelProviderError("Answer model call failed.", cause=exc) from exc

        if final.stop_reason == "refusal":
            # Text sent before the refusal is retracted by the use case.
            raise AnswerRefusedError("The answer model declined.")
        # TODO: stop_reason "max_tokens" -> mark the answer as cut and log it.
