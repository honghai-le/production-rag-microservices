"""EmbeddingModelPort adapter: Cohere Embed 4 on Amazon Bedrock (InvokeModel). Text and images, one vector space."""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from src.applications.errors import EmbeddingModelError
from src.domains import Embedding, EmbeddingInput, InputType


class CohereEmbeddingModel:
    def __init__(self, *, model_id: str, dimension: int, region: str, max_retries: int) -> None:
        # botocore's adaptive mode retries throttling with backoff and client-side rate limiting.
        retry = Config(retries={"max_attempts": max_retries, "mode": "adaptive"})
        self._client = boto3.client("bedrock-runtime", region_name=region, config=retry)
        self._s3 = boto3.client("s3", region_name=region)
        self._model_id = model_id
        self._dimension = dimension

    @property
    def model_id(self) -> str:
        return self._model_id

    @property
    def dimension(self) -> int:
        return self._dimension

    def embed(self, batch: Sequence[EmbeddingInput], input_type: InputType) -> list[Embedding]:
        # TODO: check the request and response shape against the Bedrock docs for Cohere Embed 4.
        body: dict[str, Any] = {
            "input_type": input_type.value,
            "embedding_types": ["float"],
            "output_dimension": self._dimension,
            "truncate": "RIGHT",
        }
        if len(batch) == 1 and batch[0].image_uri:
            # Text and image together in one input: a figure and its caption get one vector.
            body["inputs"] = [
                {
                    "content": [
                        {"type": "text", "text": batch[0].text},
                        {"type": "image_url", "image_url": self._data_uri(batch[0].image_uri)},
                    ]
                }
            ]
        else:
            body["texts"] = [item.text for item in batch]

        try:
            response = self._client.invoke_model(modelId=self._model_id, body=json.dumps(body))
        except (BotoCoreError, ClientError) as exc:
            raise EmbeddingModelError("Embedding model call failed.", cause=exc) from exc

        vectors = json.loads(response["body"].read())["embeddings"]["float"]
        return [Embedding(key=item.key, vector=vector) for item, vector in zip(batch, vectors, strict=True)]

    def _data_uri(self, image_uri: str) -> str:
        # TODO: read s3://bucket/key with self._s3, shrink to the model's image limit,
        # return "data:image/png;base64,...".
        raise NotImplementedError
