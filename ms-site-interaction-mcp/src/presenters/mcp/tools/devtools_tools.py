"""Optional tools, each behind a tag that ENABLED_TOOL_TAGS must list (all off by default)."""

from __future__ import annotations

from typing import Annotated

from fastmcp import Context, FastMCP
from mcp.types import InputRequiredResult
from pydantic import Field

from src.applications.dtos import ConfirmationNeeded
from src.presenters.mcp.confirmation import approved_token, ask_user
from src.presenters.mcp.context import current_caller, server_state
from src.presenters.mcp.formatting import content_text, outcome_text
from src.presenters.mcp.tools.params import ACTS, ACTS_DESTRUCTIVE, READ_ONLY, Handle, Ref


def register(mcp: FastMCP, *, timeout: float) -> None:
    @mcp.tool(
        name="browser_evaluate",
        title="Run a script in the page",
        annotations=ACTS_DESTRUCTIVE,
        tags={"javascript"},
        timeout=timeout,
    )
    async def browser_evaluate(
        ctx: Context,
        handle: Handle,
        expression: Annotated[str, Field(max_length=2000, description="A JavaScript expression or function.")],
    ) -> str:
        """Run JavaScript in the active page and return its result. Interactive sites only."""
        state = server_state(ctx)
        content = await state.devtools.evaluate(current_caller(state.settings), handle, expression)
        return content_text(content, source="script result")

    @mcp.tool(
        name="browser_console_messages",
        title="Read console messages",
        annotations=READ_ONLY,
        tags={"devtools"},
        timeout=timeout,
    )
    async def browser_console_messages(ctx: Context, handle: Handle) -> str:
        """Console messages the page logged during earlier tool calls (the most recent ones)."""
        state = server_state(ctx)
        return content_text(await state.devtools.console(current_caller(state.settings), handle), source="console")

    @mcp.tool(
        name="browser_network_requests",
        title="List network requests",
        annotations=READ_ONLY,
        tags={"devtools"},
        timeout=timeout,
    )
    async def browser_network_requests(ctx: Context, handle: Handle) -> str:
        """Responses the page received during earlier tool calls: status, method and URL."""
        state = server_state(ctx)
        return content_text(await state.devtools.network(current_caller(state.settings), handle), source="network")

    @mcp.tool(
        name="browser_click_at",
        title="Click at a point",
        annotations=ACTS_DESTRUCTIVE,
        tags={"vision"},
        timeout=timeout,
    )
    async def browser_click_at(
        ctx: Context,
        handle: Handle,
        x: Annotated[float, Field(ge=0, description="Pixels from the left of the viewport.")],
        y: Annotated[float, Field(ge=0, description="Pixels from the top of the viewport.")],
    ) -> str | InputRequiredResult:
        """Click at a point of the last screenshot, for elements the snapshot does not show (e.g. a canvas)."""
        state = server_state(ctx)
        caller = current_caller(state.settings)
        result = await state.devtools.click_at(caller, handle, x, y, approved=approved_token(ctx))
        return ask_user(ctx, result) if isinstance(result, ConfirmationNeeded) else outcome_text(result)

    @mcp.tool(name="browser_file_upload", title="Attach files", annotations=ACTS, tags={"files"}, timeout=timeout)
    async def browser_file_upload(
        ctx: Context,
        handle: Handle,
        ref: Ref,
        file_names: Annotated[list[str], Field(min_length=1, max_length=5, description="Names of prepared files.")],
    ) -> str:
        """Attach files that were prepared for upload to a file field. It does not submit the form."""
        state = server_state(ctx)
        return outcome_text(await state.devtools.upload(current_caller(state.settings), handle, ref, file_names))
