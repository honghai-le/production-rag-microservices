from __future__ import annotations

import logging
import uuid

from src.applications.dtos import Outcome
from src.applications.errors import SessionLimitError, SiteNotAllowedError
from src.applications.use_cases.browser_calls import BrowserCalls
from src.domains import Caller, is_expired, new_session

logger = logging.getLogger(__name__)


class OpenBrowserUseCase:
    """browser_open: a new isolated browser for the caller, optionally on a first page."""

    def __init__(self, calls: BrowserCalls) -> None:
        self._calls = calls

    async def execute(self, caller: Caller, url: str | None) -> tuple[str, Outcome | None]:
        calls = self._calls
        if url:
            # Refuse a page that is not allowed before a browser is started (and billed).
            reason = await calls.guard_for(await calls.policy())(url)
            if reason:
                raise SiteNotAllowedError(reason)
        await self._check_limit(caller)
        backend = await calls.browser.start(timeout_seconds=calls.limits.max_seconds)
        session = new_session(str(uuid.uuid4()), caller.key, backend, now=calls.clock(), limits=calls.limits)
        await calls.store.put(session)
        logger.info("browser.open", extra={"owner": caller.key, "backend": backend.backend})
        if not url:
            return session.handle, None
        try:
            async with calls.attach(caller, session.handle) as call:
                await call.goto(url)
                state, notes = await call.finish()
                outcome = Outcome(summary=f"Opened {url}.", state=state, notes=notes)
        except Exception:
            await calls.end(session)
            raise
        return session.handle, outcome

    async def _check_limit(self, caller: Caller) -> None:
        calls = self._calls
        live = []
        for session in await calls.store.list_for(caller.key):
            if is_expired(session, now=calls.clock(), limits=calls.limits):
                await calls.end(session)
            else:
                live.append(session)
        if len(live) >= calls.limits.per_user:
            raise SessionLimitError(
                f"You already have {len(live)} open browser(s), the most allowed. Close one with browser_close first."
            )


class CloseBrowserUseCase:
    """browser_close: stop the browser. Closing one that is already gone is not an error."""

    def __init__(self, calls: BrowserCalls) -> None:
        self._calls = calls

    async def execute(self, caller: Caller, handle: str) -> str:
        session = await self._calls.store.get(caller.key, handle.strip())
        if session is None:
            return "No open browser with this handle; it was already closed or timed out."
        await self._calls.end(session)
        logger.info("browser.close", extra={"owner": caller.key})
        return "Browser closed."
