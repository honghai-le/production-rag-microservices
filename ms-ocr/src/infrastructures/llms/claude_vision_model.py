"""VisionModelPort adapter: Claude Opus 5.5 vision on Amazon Bedrock (sync client: one Lambda, one file)."""

from __future__ import annotations

import base64
from typing import Any

import anthropic
from anthropic.lib.bedrock import AnthropicBedrockMantle

from src.applications.errors import VisionModelError
from src.domains import PageImage
from src.domains.prompts import OCR_PROMPT


class ClaudeVisionModel:
    def __init__(self, client: AnthropicBedrockMantle, *, model_id: str, effort: str, max_tokens: int) -> None:
        self._client = client
        self._model_id = model_id
        self._effort = effort
        self._max_tokens = max_tokens

    @property
    def model_id(self) -> str:
        return self._model_id

    def read_page(self, image: PageImage) -> str:
        content: list[dict[str, Any]] = [
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": image.media_type,
                    "data": base64.b64encode(image.data).decode(),
                },
            },
            {"type": "text", "text": OCR_PROMPT},
        ]
        try:
            response = self._client.messages.create(
                model=self._model_id,
                max_tokens=self._max_tokens,
                output_config={"effort": self._effort},
                messages=[{"role": "user", "content": content}],
            )
        except anthropic.APIError as exc:
            raise VisionModelError("Vision model call failed.", detail={"page": image.page}, cause=exc) from exc

        if response.stop_reason == "refusal":
            raise VisionModelError("The model declined the page.", detail={"page": image.page})
        if response.stop_reason == "max_tokens":
            raise VisionModelError("The page did not fit in OCR_MAX_TOKENS.", detail={"page": image.page})
        return "".join(block.text for block in response.content if block.type == "text")
