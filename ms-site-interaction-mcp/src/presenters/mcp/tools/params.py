"""Parameter types shared by the tools: the descriptions are what the agent reads."""

from __future__ import annotations

from typing import Annotated

from pydantic import BaseModel, Field

Handle = Annotated[str, Field(description="The handle browser_open returned.")]
Ref = Annotated[str, Field(description="Element ref from the last browser_snapshot or browser_find, e.g. e12.")]
OptionalRef = Annotated[
    str | None, Field(description="Element ref to limit this to one element; leave empty for the whole page.")
]

# Hints shared by the tools (MCP tool annotations). Every tool reaches websites: openWorldHint.
READ_ONLY = {"readOnlyHint": True, "destructiveHint": False, "idempotentHint": True, "openWorldHint": True}
ACTS = {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True}
# May press buttons that change something on the site (sensitive ones are still guarded).
ACTS_DESTRUCTIVE = {"readOnlyHint": False, "destructiveHint": True, "idempotentHint": False, "openWorldHint": True}


class FormField(BaseModel):
    ref: str = Field(description="Ref of the field.")
    value: str = Field(description='Text to put in the field, or "true"/"false" for a checkbox, radio or switch.')
