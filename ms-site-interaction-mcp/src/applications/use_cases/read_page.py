from __future__ import annotations

from src.applications.dtos import Outcome, PageContent, Screenshot
from src.applications.use_cases.browser_calls import BrowserCalls
from src.domains import Caller, add_refs, clip, find_lines


class ReadPageUseCase:
    """The read-only tools: snapshot, find, text, screenshot, tab list. Allowed on every listed site."""

    def __init__(
        self, calls: BrowserCalls, *, max_snapshot_chars: int, max_refs: int, max_text_chars: int, max_find_results: int
    ) -> None:
        self._calls = calls
        self._max_snapshot_chars = max_snapshot_chars
        self._max_refs = max_refs
        self._max_text_chars = max_text_chars
        self._max_find_results = max_find_results

    async def snapshot(self, caller: Caller, handle: str) -> PageContent:
        async with self._calls.attach(caller, handle) as call:
            snapshot = add_refs(
                await call.driver.aria_tree(), max_chars=self._max_snapshot_chars, max_refs=self._max_refs
            )
            call.refs, call.refs_url = snapshot.refs, await call.url()
            state, notes = await call.finish()
            return PageContent(content=snapshot.text, truncated=snapshot.truncated, state=state, notes=notes)

    async def find(self, caller: Caller, handle: str, query: str) -> PageContent:
        """Lines of a fresh snapshot that contain the query, with their refs: for long pages."""
        async with self._calls.attach(caller, handle) as call:
            snapshot = add_refs(
                await call.driver.aria_tree(), max_chars=self._max_snapshot_chars, max_refs=self._max_refs
            )
            call.refs, call.refs_url = snapshot.refs, await call.url()
            lines = find_lines(snapshot, query, limit=self._max_find_results + 1)
            truncated = len(lines) > self._max_find_results
            content = "\n".join(lines[: self._max_find_results]) or f'Nothing on this page matches "{query}".'
            state, notes = await call.finish()
            return PageContent(content=content, truncated=truncated, state=state, notes=notes)

    async def text(self, caller: Caller, handle: str, ref: str | None, offset: int) -> PageContent:
        async with self._calls.attach(caller, handle) as call:
            target = call.element(ref) if ref else None
            text = await call.driver.visible_text(target)
            part, truncated = clip(text[max(offset, 0) :], self._max_text_chars)
            next_offset = max(offset, 0) + len(part) if truncated else None
            state, notes = await call.finish()
            return PageContent(content=part, truncated=truncated, state=state, notes=notes, next_offset=next_offset)

    async def screenshot(self, caller: Caller, handle: str, ref: str | None, full_page: bool) -> Screenshot:
        async with self._calls.attach(caller, handle) as call:
            target = call.element(ref) if ref else None
            png = await call.driver.screenshot(full_page=full_page, target=target)
            state, notes = await call.finish()
            return Screenshot(png=png, state=state, notes=notes)

    async def tabs(self, caller: Caller, handle: str) -> Outcome:
        async with self._calls.attach(caller, handle) as call:
            state, notes = await call.finish()
            return Outcome(summary="Open tabs listed.", state=state, notes=notes)
