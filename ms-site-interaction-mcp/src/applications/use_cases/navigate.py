from __future__ import annotations

from typing import Literal

from src.applications.dtos import Outcome
from src.applications.errors import InvalidInputError
from src.applications.use_cases.browser_calls import BLANK, BrowserCall, BrowserCalls
from src.domains import Caller

MAX_TABS = 8


class NavigateUseCase:
    """Opening pages and moving between tabs. Every page must be on the site list."""

    def __init__(self, calls: BrowserCalls) -> None:
        self._calls = calls

    async def goto(self, caller: Caller, handle: str, url: str) -> Outcome:
        url = url.strip()
        if not url:
            raise InvalidInputError("Give the URL to open, starting with https://.")
        async with self._calls.attach(caller, handle) as call:
            await call.goto(url)
            return await _outcome(call, f"Opened {url}.")

    async def history(self, caller: Caller, handle: str, direction: Literal["back", "forward"]) -> Outcome:
        async with self._calls.attach(caller, handle) as call:
            await call.driver.history(direction)
            return await _outcome(call, f"Went {direction}.")

    async def new_tab(self, caller: Caller, handle: str, url: str | None) -> Outcome:
        async with self._calls.attach(caller, handle) as call:
            if len(await call.driver.tabs()) >= MAX_TABS:
                raise InvalidInputError(f"At most {MAX_TABS} tabs can be open. Close one first.")
            index = await call.driver.new_tab()
            if url:
                await call.goto(url.strip())
            return await _outcome(call, f"Opened tab {index}{f' on {url}' if url else ''}; it is now the active tab.")

    async def select_tab(self, caller: Caller, handle: str, index: int) -> Outcome:
        async with self._calls.attach(caller, handle) as call:
            await _check_index(call, index)
            await call.driver.select_tab(index)
            return await _outcome(call, f"Tab {index} is now the active tab.")

    async def close_tab(self, caller: Caller, handle: str, index: int) -> Outcome:
        async with self._calls.attach(caller, handle) as call:
            await _check_index(call, index)
            if len(await call.driver.tabs()) == 1:
                await call.driver.goto(BLANK)  # the browser keeps one tab; browser_close ends the session
                return await _outcome(call, "That was the last tab; it now shows a blank page.")
            await call.driver.close_tab(index)
            return await _outcome(call, f"Closed tab {index}.")


async def _check_index(call: BrowserCall, index: int) -> None:
    count = len(await call.driver.tabs())
    if not 0 <= index < count:
        raise InvalidInputError(f"There is no tab {index}; tabs are numbered 0 to {count - 1}.")


async def _outcome(call: BrowserCall, summary: str) -> Outcome:
    state, notes = await call.finish()
    return Outcome(summary=summary, state=state, notes=notes)
