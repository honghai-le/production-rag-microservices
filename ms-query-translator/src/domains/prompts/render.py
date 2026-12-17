"""Fill a prompt's {{NAME}} placeholders.

str.format is not used: it turns {{NAME}} into a literal {NAME}, and any brace in the FAQ or scope
text would break it. Every placeholder must get a value and every value must have a placeholder,
so a renamed placeholder fails at startup instead of sending a half-filled prompt.
"""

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
    # One pass: a value that itself contains {{...}} is inserted as text, never filled again.
    return PLACEHOLDER.sub(lambda match: values[match.group(1)], template)
