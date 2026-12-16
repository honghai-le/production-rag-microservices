from __future__ import annotations

from typing import Any

from src.domains import Policy


def parse_policy(document: dict[str, Any]) -> Policy:
    """Validate the YAML document and build a Policy. Raise InvalidPolicyError when it is invalid."""
    # TODO: check required keys, that every scenario name exists, and that dates parse.
    raise NotImplementedError
