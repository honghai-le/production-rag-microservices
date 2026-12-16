"""GoldenSetPort adapter: golden/golden_set.jsonl and golden/gates.yaml in the repository."""

from __future__ import annotations

import asyncio
import json

import yaml

from src.applications.ports import Gates
from src.domains import GoldenCase


class GoldenSetFiles:
    def __init__(self, *, golden_path: str, gates_path: str) -> None:
        self._golden_path = golden_path
        self._gates_path = gates_path

    async def load_cases(self) -> list[GoldenCase]:
        return await asyncio.to_thread(self._load_cases)

    async def load_gates(self) -> Gates:
        return await asyncio.to_thread(self._load_gates)

    async def last_release_metrics(self) -> dict[str, float] | None:
        # TODO: read the last passing release's metrics (S3 or CloudWatch) to apply max_regression.
        return None

    def _load_cases(self) -> list[GoldenCase]:
        with open(self._golden_path, encoding="utf-8") as file:
            return [GoldenCase(**json.loads(line)) for line in file if line.strip()]

    def _load_gates(self) -> Gates:
        with open(self._gates_path, encoding="utf-8") as file:
            document = yaml.safe_load(file)
        rules = document["gates"]
        return Gates(
            minimums={name: float(rule["min"]) for name, rule in rules.items() if "min" in rule},
            maximums={name: float(rule["max"]) for name, rule in rules.items() if "max" in rule},
            max_regression=float(document.get("max_regression", 0.02)),
        )
