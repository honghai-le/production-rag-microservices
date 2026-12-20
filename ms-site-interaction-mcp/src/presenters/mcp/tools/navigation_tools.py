from __future__ import annotations

from typing import Annotated, Literal

from fastmcp import Context, FastMCP
from fastmcp.exceptions import ToolError
from pydantic import Field

from src.presenters.mcp.context import current_caller, server_state
from src.presenters.mcp.formatting import outcome_text
from src.presenters.mcp.tools.params import ACTS, Handle


def register(mcp: FastMCP, *, timeout: float) -> None:
    @mcp.tool(name="browser_navigate", title="Open a page", annotations=ACTS, timeout=timeout)
    async def browser_navigate(
        ctx: Context,
        handle: Handle,
        url: Annotated[str, Field(description="Page to open, https://...")],
    ) -> str:
        """Open a page in the active tab. Only sites on the allowed list open; a redirect to another site is
        stopped. The refs of the previous page are dropped: call browser_snapshot next.
        """
        state = server_state(ctx)
        return outcome_text(await state.navigate.goto(current_caller(state.settings), handle, url))

    @mcp.tool(name="browser_navigate_back", title="Go back", annotations=ACTS, timeout=timeout)
    async def browser_navigate_back(ctx: Context, handle: Handle) -> str:
        """Go back to the previous page of the active tab, like the browser's back button."""
        state = server_state(ctx)
        return outcome_text(await state.navigate.history(current_caller(state.settings), handle, "back"))

    @mcp.tool(name="browser_manage_tab", title="Open, switch or close a tab", annotations=ACTS, timeout=timeout)
    async def browser_manage_tab(
        ctx: Context,
        handle: Handle,
        action: Annotated[Literal["new", "select", "close"], Field(description="What to do with a tab.")],
        index: Annotated[int | None, Field(ge=0, description="Tab number, for select and close.")] = None,
        url: Annotated[str | None, Field(description="Page to open in the new tab (optional).")] = None,
    ) -> str:
        """Open a new tab (and make it active), make another tab active, or close a tab. browser_list_tabs
        shows the tab numbers.
        """
        state = server_state(ctx)
        caller = current_caller(state.settings)
        if action == "new":
            return outcome_text(await state.navigate.new_tab(caller, handle, url))
        if index is None:
            raise ToolError(f"Give the index of the tab to {action}.")
        if action == "select":
            return outcome_text(await state.navigate.select_tab(caller, handle, index))
        return outcome_text(await state.navigate.close_tab(caller, handle, index))
