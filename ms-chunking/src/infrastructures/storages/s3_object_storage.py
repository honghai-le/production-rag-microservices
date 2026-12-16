"""ObjectStoragePort adapter: Amazon S3."""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import asdict
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from src.applications.errors import DependencyUnavailableError
from src.domains import Chunk, ObjectLocation


class S3ObjectStorage:
    def __init__(self, *, region: str) -> None:
        self._s3 = boto3.client("s3", region_name=region)

    def read_json(self, location: ObjectLocation) -> dict[str, Any]:
        try:
            body = self._s3.get_object(Bucket=location.bucket, Key=location.key)["Body"].read()
        except (BotoCoreError, ClientError) as exc:
            raise DependencyUnavailableError("S3 read failed.", detail={"key": location.key}, cause=exc) from exc
        document: dict[str, Any] = json.loads(body)
        return document

    def write_jsonl(self, location: ObjectLocation, chunks: Iterable[Chunk]) -> None:
        lines = (json.dumps(asdict(chunk), ensure_ascii=False) for chunk in chunks)
        try:
            self._s3.put_object(
                Bucket=location.bucket,
                Key=location.key,
                Body="\n".join(lines).encode("utf-8"),
                ContentType="application/x-ndjson",
            )
        except (BotoCoreError, ClientError) as exc:
            raise DependencyUnavailableError("S3 write failed.", detail={"key": location.key}, cause=exc) from exc
