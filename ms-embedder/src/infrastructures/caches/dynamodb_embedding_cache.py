"""EmbeddingCachePort adapter: DynamoDB, keyed by model#dimension#chunk_id, expired by TTL."""

from __future__ import annotations

import time
from collections.abc import Iterable, Sequence

import boto3

from src.domains import Embedding


class DynamoDbEmbeddingCache:
    def __init__(self, table_name: str, *, region: str, model_id: str, dimension: int, ttl_days: int) -> None:
        self._table = boto3.resource("dynamodb", region_name=region).Table(table_name)
        self._prefix = f"{model_id}#{dimension}#"
        self._ttl_seconds = ttl_days * 86400

    def get_many(self, keys: Sequence[str]) -> dict[str, list[float]]:
        # TODO: batch_get_item in pages of 100, retry UnprocessedKeys; vectors stored as binary float32.
        # A cache failure is a miss, never an error.
        raise NotImplementedError

    def put_many(self, embeddings: Iterable[Embedding]) -> None:
        expires_at = int(time.time()) + self._ttl_seconds
        with self._table.batch_writer() as writer:
            for embedding in embeddings:
                # TODO: store the vector as binary float32 (a list of Decimals is large and slow).
                writer.put_item(Item={"cache_key": self._prefix + embedding.key, "expires_at": expires_at})
