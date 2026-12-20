"""Tools that act on a page. On a read-only site only links and page tabs can be clicked.

A step that looks like a purchase, a message being sent, terms being accepted or an account change
is refused or needs the user's approval first (see confirmation.py). Password and payment fields are
never typed into.
"""

from __future__ import annotations

from typing import Annotated

from fastmcp import Context, FastMCP
from mcp.types import InputRequiredResult
from pydantic import Field

from src.applications.dtos import ConfirmationNeeded, Outcome
from src.applications.use_cases import FieldValue
from src.presenters.mcp.confirmation import approved_token, ask_user
from src.presenters.mcp.context import current_caller, server_state
from src.presenters.mcp.formatting import outcome_text
from src.presenters.mcp.tools.params import ACTS, ACTS_DESTRUCTIVE, FormField, Handle, Ref


def _answer(ctx: Context, result: Outcome | ConfirmationNeeded) -> str | InputRequiredResult:
    return ask_user(ctx, result) if isinstance(result, ConfirmationNeeded) else outcome_text(result)


def register(mcp: FastMCP, *, timeout: float, max_wait_seconds: float) -> None:
    @mcp.tool(name="browser_click", title="Click an element", annotations=ACTS_DESTRUCTIVE, timeout=timeout)
    async def browser_click(
        ctx: Context,
        handle: Handle,
        ref: Ref,
        double_click: Annotated[bool, Field(description="Double-click instead of a single click.")] = False,
    ) -> str | InputRequiredResult:
        """Click a link, button, tab, checkbox or other element. A purchase, a message being sent or terms
        being accepted needs the user's approval first; your client asks them.
        """
        state = server_state(ctx)
        result = await state.interact.click(
            current_caller(state.settings), handle, ref, double=double_click, approved=approved_token(ctx)
        )
        return _answer(ctx, result)

    @mcp.tool(name="browser_hover", title="Hover over an element", annotations=ACTS, timeout=timeout)
    async def browser_hover(ctx: Context, handle: Handle, ref: Ref) -> str:
        """Move the mouse over an element, e.g. to open a menu or show a tooltip."""
        state = server_state(ctx)
        return outcome_text(await state.interact.hover(current_caller(state.settings), handle, ref))

    @mcp.tool(name="browser_type", title="Type into a field", annotations=ACTS_DESTRUCTIVE, timeout=timeout)
    async def browser_type(
        ctx: Context,
        handle: Handle,
        ref: Ref,
        text: Annotated[str, Field(max_length=5000, description="Text to type. It replaces what the field holds.")],
        submit: Annotated[bool, Field(description="Press Enter afterwards, e.g. to search.")] = False,
    ) -> str | InputRequiredResult:
        """Type into a text field. Never used for passwords, codes or payment details: ask the user to enter
        those themselves.
        """
        state = server_state(ctx)
        result = await state.interact.type(
            current_caller(state.settings), handle, ref, text, submit=submit, approved=approved_token(ctx)
        )
        return _answer(ctx, result)

    @mcp.tool(name="browser_fill_form", title="Fill in several fields", annotations=ACTS, timeout=timeout)
    async def browser_fill_form(
        ctx: Context,
        handle: Handle,
        fields: Annotated[list[FormField], Field(min_length=1, max_length=20, description="Fields and values.")],
    ) -> str:
        """Fill in several fields at once (text, checkboxes, radios, switches). It does not submit the form."""
        state = server_state(ctx)
        values = [FieldValue(ref=field.ref, value=field.value) for field in fields]
        return outcome_text(await state.interact.fill_form(current_caller(state.settings), handle, values))

    @mcp.tool(name="browser_select_option", title="Choose from a list", annotations=ACTS, timeout=timeout)
    async def browser_select_option(
        ctx: Context,
        handle: Handle,
        ref: Ref,
        values: Annotated[list[str], Field(min_length=1, description="Options to choose, by label or value.")],
    ) -> str:
        """Choose one or more options of a drop-down list (a select element)."""
        state = server_state(ctx)
        return outcome_text(await state.interact.select(current_caller(state.settings), handle, ref, values))

    @mcp.tool(name="browser_press_key", title="Press a key", annotations=ACTS_DESTRUCTIVE, timeout=timeout)
    async def browser_press_key(
        ctx: Context,
        handle: Handle,
        key: Annotated[str, Field(description="Key name, e.g. Enter, Escape, PageDown, ArrowDown, Control+A.")],
    ) -> str | InputRequiredResult:
        """Press a key on the focused element. Enter that submits a form is guarded like the form's button."""
        state = server_state(ctx)
        result = await state.interact.press(current_caller(state.settings), handle, key, approved=approved_token(ctx))
        return _answer(ctx, result)

    @mcp.tool(name="browser_wait_for", title="Wait for the page", annotations=ACTS, timeout=timeout)
    async def browser_wait_for(
        ctx: Context,
        handle: Handle,
        text: Annotated[str | None, Field(description="Wait until this text is visible.")] = None,
        text_gone: Annotated[str | None, Field(description="Wait until this text is gone.")] = None,
        seconds: Annotated[float | None, Field(gt=0, le=max_wait_seconds, description="Or just wait.")] = None,
    ) -> str:
        """Wait for text to appear or disappear, or for a number of seconds, e.g. after a search."""
        state = server_state(ctx)
        outcome = await state.interact.wait_for(
            current_caller(state.settings), handle, text=text, text_gone=text_gone, seconds=seconds
        )
        return outcome_text(outcome)

    @mcp.tool(name="browser_handle_dialog", title="Answer the next dialog", annotations=ACTS, timeout=timeout)
    async def browser_handle_dialog(
        ctx: Context,
        handle: Handle,
        accept: Annotated[bool, Field(description="Accept (OK) instead of dismiss (Cancel).")],
        prompt_text: Annotated[str | None, Field(description="Text to enter in a prompt dialog.")] = None,
    ) -> str:
        """Set how the next alert, confirm or prompt dialog is answered. Dialogs are dismissed unless you call
        this first, then repeat the action that opens the dialog.
        """
        state = server_state(ctx)
        return await state.interact.arm_dialog(
            current_caller(state.settings), handle, accept=accept, prompt_text=prompt_text
        )
