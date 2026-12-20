"""Tools that are off unless a deployment turns on their tag (ENABLED_TOOL_TAGS).

- javascript: run a script in the page. It can do anything a user can, so interactive sites only.
- devtools: console messages and network requests seen during earlier tool calls.
- vision: click at a point of a screenshot. The element under the point is guarded like a click.
- files: upload a file from UPLOAD_DIR only, by file name.
"""

from __future__ import annotations

import os

from src.applications.dtos import ConfirmationNeeded, Outcome, PageContent
from src.applications.errors import InvalidInputError, ProviderConfigurationError
from src.applications.use_cases.browser_calls import BrowserCall, BrowserCalls
from src.domains import Caller, ElementRef, clip, may_change, may_click

MAX_SCRIPT_CHARS = 2000
MAX_UPLOAD_FILES = 5


class DevtoolsUseCase:
    def __init__(self, calls: BrowserCalls, *, max_text_chars: int, upload_dir: str) -> None:
        self._calls = calls
        self._max_text_chars = max_text_chars
        self._upload_dir = upload_dir

    async def evaluate(self, caller: Caller, handle: str, expression: str) -> PageContent:
        if not expression.strip() or len(expression) > MAX_SCRIPT_CHARS:
            raise InvalidInputError(f"Give a script of at most {MAX_SCRIPT_CHARS} characters.")
        async with self._calls.attach(caller, handle) as call:
            await call.refuse_unless(may_change(await call.access()), "running scripts")
            result, truncated = clip(await call.driver.evaluate(expression), self._max_text_chars)
            state, notes = await call.finish()
            return PageContent(content=result, truncated=truncated, state=state, notes=notes)

    async def console(self, caller: Caller, handle: str) -> PageContent:
        session = await self._calls.load(caller, handle)
        content = "\n".join(session.console) or "No console messages were seen during tool calls."
        return PageContent(content=content, truncated=False, state=None)

    async def network(self, caller: Caller, handle: str) -> PageContent:
        session = await self._calls.load(caller, handle)
        content = "\n".join(session.network) or "No requests were seen during tool calls."
        return PageContent(content=content, truncated=False, state=None)

    async def click_at(
        self, caller: Caller, handle: str, x: float, y: float, *, approved: str | None
    ) -> Outcome | ConfirmationNeeded:
        async with self._calls.attach(caller, handle) as call:
            role, label = await call.driver.element_at(x, y)
            element = ElementRef(ref=f"point({x:g},{y:g})", role=role, name=label, nth=0)
            await call.refuse_unless(may_click(await call.access(), element), f"pressing {element.describe()}")
            if needed := await call.confirm(element, "click", approved):
                return needed
            await call.driver.click_at(x, y)
            return await _outcome(call, f"Clicked at ({x:g}, {y:g}) on {element.describe()}.")

    async def upload(self, caller: Caller, handle: str, ref: str, file_names: list[str]) -> Outcome:
        paths = self._paths(file_names)
        async with self._calls.attach(caller, handle) as call:
            element = call.element(ref)
            await call.refuse_unless(may_change(await call.access()), "uploading files")
            await call.driver.upload(element, paths)
            summary = f"Attached {len(paths)} file(s) to {element.describe()}. Nothing was submitted."
            return await _outcome(call, summary)

    def _paths(self, file_names: list[str]) -> tuple[str, ...]:
        if not self._upload_dir:
            raise ProviderConfigurationError("File upload is on but UPLOAD_DIR is not set.")
        if not file_names or len(file_names) > MAX_UPLOAD_FILES:
            raise InvalidInputError(f"Give between 1 and {MAX_UPLOAD_FILES} file names.")
        root = os.path.realpath(self._upload_dir)
        paths = []
        for name in file_names:
            path = os.path.realpath(os.path.join(root, name))
            # File names only: no folders, no way out of UPLOAD_DIR (.. or links).
            if os.path.dirname(path) != root or not os.path.isfile(path):
                raise InvalidInputError(f"{name} is not a file in the upload folder.")
            paths.append(path)
        return tuple(paths)


async def _outcome(call: BrowserCall, summary: str) -> Outcome:
    state, notes = await call.finish()
    return Outcome(summary=summary, state=state, notes=notes)
