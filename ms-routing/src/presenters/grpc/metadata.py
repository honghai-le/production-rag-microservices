from __future__ import annotations

import uuid
from typing import Any

REQUEST_ID_KEY = "x-request-id"


def request_id_from(context: Any) -> str:
    """The caller's x-request-id metadata (ms-chatbot sends the interaction id), or a new id."""
    for key, value in context.invocation_metadata() or ():
        if key == REQUEST_ID_KEY:
            return str(value)
    return str(uuid.uuid4())
