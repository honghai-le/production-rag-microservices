from __future__ import annotations

import asyncio
import json

import boto3


async def read_secret_field(secret_id: str, field: str, *, region: str) -> str:
    """One field of a JSON secret in Secrets Manager, read once at startup."""

    def _read() -> str:
        secret = boto3.client("secretsmanager", region_name=region).get_secret_value(SecretId=secret_id)
        return str(json.loads(secret["SecretString"])[field])  # TODO: match the secret's real shape

    return await asyncio.to_thread(_read)
