"""Request-scoped values: set by the HTTP middleware, read by outgoing clients."""

from __future__ import annotations

from contextvars import ContextVar

request_id_var: ContextVar[str] = ContextVar("request_id", default="")
