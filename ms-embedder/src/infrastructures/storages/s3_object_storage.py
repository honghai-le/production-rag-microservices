"""ObjectStoragePort adapter: Amazon S3, JSON Lines."""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from src.applications.errors import DependencyUnavailableError
from src.domains import ObjectLocation


class S3ObjectStorage:
    def __init__(self, *, region: str) -> None:
        self._s3 = boto3.client("s3", region_name=region)

    def read_jsonl(self, location: ObjectLocation) -> list[dict[str, Any]]:
        try:
            body = self._s3.get_object(Bucket=location.bucket, Key=location.key)["Body"].read().decode("utf-8")
        except (BotoCoreError, ClientError) as exc:
            raise DependencyUnavailableError("S3 read failed.", detail={"key": location.key}, cause=exc) from exc
        return [json.loads(line) for line in body.splitlines() if line.strip()]

    def write_jsonl(self, location: ObjectLocation, rows: Iterable[dict[str, Any]]) -> None:
        body = "\n".join(json.dumps(row) for row in rows)
        try:
            self._s3.put_object(
                Bucket=location.bucket,
                Key=location.key,
                Body=body.encode("utf-8"),
                ContentType="application/x-ndjson",
            )
        except (BotoCoreError, ClientError) as exc:
            raise DependencyUnavailableError("S3 write failed.", detail={"key": location.key}, cause=exc) from exc
