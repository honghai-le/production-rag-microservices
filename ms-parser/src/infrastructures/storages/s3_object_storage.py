"""ObjectStoragePort adapter: Amazon S3."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from src.applications.errors import DependencyUnavailableError
from src.domains import ObjectLocation


class S3ObjectStorage:
    def __init__(self, *, region: str) -> None:
        self._s3 = boto3.client("s3", region_name=region)

    def download(self, location: ObjectLocation, target: Path) -> int:
        try:
            self._s3.download_file(location.bucket, location.key, str(target))
        except (BotoCoreError, ClientError) as exc:
            raise DependencyUnavailableError("S3 download failed.", detail={"key": location.key}, cause=exc) from exc
        return target.stat().st_size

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
