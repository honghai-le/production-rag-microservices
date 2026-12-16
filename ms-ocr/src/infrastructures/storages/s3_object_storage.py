"""ObjectStoragePort adapter: Amazon S3."""

from __future__ import annotations

import json
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from src.applications.errors import DependencyUnavailableError
from src.domains import ObjectLocation


class S3ObjectStorage:
    def __init__(self, *, region: str) -> None:
        self._s3 = boto3.client("s3", region_name=region)

    def read(self, location: ObjectLocation) -> bytes:
        try:
            body: bytes = self._s3.get_object(Bucket=location.bucket, Key=location.key)["Body"].read()
        except (BotoCoreError, ClientError) as exc:
            raise DependencyUnavailableError("S3 read failed.", detail={"key": location.key}, cause=exc) from exc
        return body

    def write_json(self, location: ObjectLocation, document: dict[str, Any]) -> None:
        try:
            self._s3.put_object(
                Bucket=location.bucket,
                Key=location.key,
                Body=json.dumps(document, ensure_ascii=False).encode("utf-8"),
                ContentType="application/json",
            )
        except (BotoCoreError, ClientError) as exc:
            raise DependencyUnavailableError("S3 write failed.", detail={"key": location.key}, cause=exc) from exc
