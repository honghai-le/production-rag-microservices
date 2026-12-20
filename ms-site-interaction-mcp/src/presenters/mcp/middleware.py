from __future__ import annotations

import logging
from typing import Any

from fastmcp.exceptions import ToolError
from fastmcp.server.middleware import Middleware, MiddlewareContext

from src.applications.errors import ApplicationError

logger = logging.getLogger(__name__)


class ApplicationErrorMiddleware(Middleware):
    """An application error becomes a tool error (isError) whose message tells the agent what to do next.

    FastMCP may already have wrapped it in a masked ToolError, so its cause is checked too. Anything
    else stays masked (mask_error_details): no stack traces or internals reach the agent.
    """

    async def on_call_tool(self, context: MiddlewareContext[Any], call_next: Any) -> Any:
        try:
            return await call_next(context)
        except Exception as exc:
            error = exc if isinstance(exc, ApplicationError) else exc.__cause__
            if not isinstance(error, ApplicationError):
                if not isinstance(exc, ToolError):
                    logger.exception("tool.failed", extra={"tool": context.message.name})
                raise
            logger.info("tool.refused", extra={"tool": context.message.name, "code": error.code})
            raise ToolError(error.message) from error
