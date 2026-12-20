"""The user's approval of a sensitive step, as an MCP multi round-trip request (protocol 2026-07-28).

Round 1: the use case finds a sensitive step and returns ConfirmationNeeded. The tool answers with
InputRequiredResult: the client shows the user a form (approve: yes or no) and calls the tool again
with the answer. request_state carries the confirmation token, sealed by the server.

Round 2: the tool runs again from the top. If the user approved, the token is passed to the use case,
which recomputes it for the page as it is now. Only an identical action on the same element of the
same page runs; anything else asks again.

A client on an older protocol version cannot answer mid-call on a stateless server, so the step is
refused and the agent is told to leave it to the user.
"""

from __future__ import annotations

from fastmcp import Context
from fastmcp.exceptions import ToolError
from mcp.types import ElicitRequest, ElicitRequestFormParams, InputRequiredResult

from src.applications.dtos import ConfirmationNeeded

APPROVAL_KEY = "approval"
FIRST_PROTOCOL_WITH_INPUT_REQUESTS = "2026-07-28"
_SCHEMA = {
    "type": "object",
    "properties": {"approve": {"type": "boolean", "title": "Let the assistant do this"}},
    "required": ["approve"],
}


def _supports_input_requests(ctx: Context) -> bool:
    request_context = ctx.request_context
    version = getattr(request_context, "protocol_version", None) if request_context else None
    return isinstance(version, str) and version >= FIRST_PROTOCOL_WITH_INPUT_REQUESTS


def approved_token(ctx: Context) -> str | None:
    """The token of the step the user approved in the previous round, or None in the first round."""
    responses = ctx.input_responses
    if not responses:
        return None
    answer = responses.get(APPROVAL_KEY)
    content = (answer.content or {}) if answer is not None else {}
    if answer is None or answer.action != "accept" or content.get("approve") is not True:
        raise ToolError("The user did not approve this step, so it was not done. Do not try it again.")
    return ctx.request_state


def ask_user(ctx: Context, needed: ConfirmationNeeded) -> InputRequiredResult:
    kind = needed.guard.kind.value.replace("_", " ")
    if not _supports_input_requests(ctx):
        raise ToolError(
            f'"{needed.element.label}" looks like a {kind} step, which needs the user\'s approval, and this client '
            "cannot ask for it. Nothing was done. Tell the user what you were about to do and let them do it."
        )
    message = (
        f'The assistant wants to {needed.action} "{needed.element.label}" on {needed.state.url}. '
        f"This looks like a {kind} step. Let it go ahead?"
    )
    return InputRequiredResult(
        result_type="input_required",
        input_requests={
            APPROVAL_KEY: ElicitRequest(
                method="elicitation/create",
                params=ElicitRequestFormParams(message=message, requested_schema=_SCHEMA),
            )
        },
        request_state=needed.token,
    )
