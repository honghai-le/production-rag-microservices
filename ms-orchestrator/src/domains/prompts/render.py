"""Fill a prompt's {{NAME}} placeholders by name. Same rules as ms-query-translator's renderer."""

from __future__ import annotations

import re
from collections.abc import Mapping

PLACEHOLDER = re.compile(r"\{\{([A-Z][A-Z0-9_]*)\}\}")


def render_prompt(template: str, values: Mapping[str, str]) -> str:
    names = set(PLACEHOLDER.findall(template))
    missing = names - set(values)
    unused = set(values) - names
    if missing or unused:
        raise ValueError(f"Prompt placeholders do not match: missing={sorted(missing)}, unused={sorted(unused)}")
    return PLACEHOLDER.sub(lambda match: values[match.group(1)], template)
