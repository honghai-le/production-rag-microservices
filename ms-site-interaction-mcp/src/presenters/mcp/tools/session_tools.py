from __future__ import annotations

from typing import Annotated

from fastmcp import Context, FastMCP
from pydantic import Field

from src.presenters.mcp.context import current_caller, server_state
from src.presenters.mcp.formatting import outcome_text
from src.presenters.mcp.tools.params import Handle


def register(mcp: FastMCP, *, timeout: float) -> None:
    @mcp.tool(
        name="browser_open",
        title="Open a browser",
        annotations={"readOnlyHint": False, "destructiveHint": False, "idempotentHint": False, "openWorldHint": True},
        timeout=timeout,
    )
    async def browser_open(
        ctx: Context,
        url: Annotated[str | None, Field(description="Page to open first, https://... (optional).")] = None,
    ) -> str:
        """Start a new, isolated browser and return its handle. Pass the handle to every other browser tool.

        Only sites on the allowed list can be opened. The browser closes by itself after a while without use;
        close it with browser_close when you are done.
        """
        state = server_state(ctx)
        handle, outcome = await state.open_browser.execute(current_caller(state.settings), url)
        lines = [f"Browser opened. Handle: {handle}", "Next: browser_snapshot to see the page and get element refs."]
        if outcome:
            lines.append(outcome_text(outcome))
        return "\n".join(lines)

    @mcp.tool(
        name="browser_close",
        title="Close the browser",
        annotations={"readOnlyHint": False, "destructiveHint": True, "idempotentHint": True, "openWorldHint": False},
        timeout=timeout,
    )
    async def browser_close(ctx: Context, handle: Handle) -> str:
        """Close the browser and end its session. Its pages and anything typed into them are gone."""
        state = server_state(ctx)
        return await state.close_browser.execute(current_caller(state.settings), handle)
