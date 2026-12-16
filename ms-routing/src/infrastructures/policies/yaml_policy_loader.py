from __future__ import annotations

import asyncio

import yaml

from src.applications.errors import InvalidPolicyError
from src.domains import Policy
from src.infrastructures.policies.parser import parse_policy


class YamlPolicyLoader:
    """The bundled policy file: local runs, tests, and the reviewed source of the AppConfig profile."""

    def __init__(self, path: str) -> None:
        self._path = path

    async def load(self) -> Policy | None:
        return await asyncio.to_thread(self._load)

    def _load(self) -> Policy:
        try:
            with open(self._path, encoding="utf-8") as file:
                return parse_policy(yaml.safe_load(file))
        except (OSError, yaml.YAMLError) as exc:
            raise InvalidPolicyError("Policy file could not be read.", cause=exc) from exc
