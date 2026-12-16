"""ObjectStoragePort adapter: Amazon S3."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from typing import Any

import boto3
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from src.applications.errors import DependencyUnavailableError
from src.applications.ports import PresignedUpload
from src.domains import ObjectLocation


@contextmanager
def _s3_errors(operation: str, location: ObjectLocation) -> Iterator[None]:
    try:
        yield
    except (BotoCoreError, ClientError) as exc:
        raise DependencyUnavailableError(f"S3 {operation} failed.", detail={"key": location.key}, cause=exc) from exc


class S3ObjectStorage:
    def __init__(self, *, region: str) -> None:
        # SigV4 on the regional endpoint, so presigned uploads work in every region.
        self._s3 = boto3.client("s3", region_name=region, config=Config(signature_version="s3v4"))

    def presigned_upload(self, location: ObjectLocation, *, max_bytes: int, expires_in: int) -> PresignedUpload:
        with _s3_errors("presign", location):
            post = self._s3.generate_presigned_post(
                Bucket=location.bucket,
                Key=location.key,
                Conditions=[["content-length-range", 1, max_bytes]],
                ExpiresIn=expires_in,
            )
        return PresignedUpload(url=post["url"], fields=dict(post["fields"]))

    def copy(self, source: ObjectLocation, target: ObjectLocation) -> None:
        with _s3_errors("copy", source):
            self._s3.copy({"Bucket": source.bucket, "Key": source.key}, target.bucket, target.key)

    def move(self, source: ObjectLocation, target: ObjectLocation) -> None:
        self.copy(source, target)
        with _s3_errors("delete", source):
            self._s3.delete_object(Bucket=source.bucket, Key=source.key)

    def sha256(self, location: ObjectLocation) -> str:
        digest = hashlib.sha256()
        with _s3_errors("read", location):
            body = self._s3.get_object(Bucket=location.bucket, Key=location.key)["Body"]
            for chunk in body.iter_chunks(1024 * 1024):
                digest.update(chunk)
        return digest.hexdigest()

    def read_json(self, location: ObjectLocation) -> dict[str, Any]:
        with _s3_errors("read", location):
            body = self._s3.get_object(Bucket=location.bucket, Key=location.key)["Body"].read()
        document: dict[str, Any] = json.loads(body)
        return document

    def read_jsonl(self, location: ObjectLocation) -> list[dict[str, Any]]:
        with _s3_errors("read", location):
            body = self._s3.get_object(Bucket=location.bucket, Key=location.key)["Body"].read().decode("utf-8")
        return [json.loads(line) for line in body.splitlines() if line.strip()]

    def write_json(self, location: ObjectLocation, document: dict[str, Any]) -> None:
        with _s3_errors("write", location):
            self._s3.put_object(
                Bucket=location.bucket,
                Key=location.key,
                Body=json.dumps(document, ensure_ascii=False).encode("utf-8"),
                ContentType="application/json",
            )

    def write_jsonl(self, location: ObjectLocation, rows: Iterable[dict[str, Any]]) -> None:
        body = "\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
        with _s3_errors("write", location):
            self._s3.put_object(
                Bucket=location.bucket,
                Key=location.key,
                Body=body.encode("utf-8"),
                ContentType="application/x-ndjson",
            )
