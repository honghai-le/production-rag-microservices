from __future__ import annotations

import json

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from src.applications.errors import ProviderConfigurationError


def read_secret_field(secret_id: str, field: str, *, region: str) -> str:
    """One field of a JSON secret. Read once per execution environment."""
    try:
        secret = boto3.client("secretsmanager", region_name=region).get_secret_value(SecretId=secret_id)
        return str(json.loads(secret["SecretString"])[field])
    except (BotoCoreError, ClientError, KeyError, ValueError) as exc:
        raise ProviderConfigurationError("Secret could not be read.", detail={"field": field}, cause=exc) from exc
