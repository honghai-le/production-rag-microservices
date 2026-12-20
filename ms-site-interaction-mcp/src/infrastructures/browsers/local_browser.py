"""BrowserPort on a Chromium in this process, for local development only.

One browser per process, one isolated context per session, kept in memory: sessions are lost on
restart and are not shared between tasks, so BROWSER_BACKEND=local goes with SESSION_STORE=memory.
"""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from playwright.async_api import Browser, BrowserContext, Playwright

from src.applications.errors import SessionNotFoundError
from src.applications.ports import ConnectOptions
from src.domains import BackendSession

from .playwright_driver import PlaywrightDriver

BACKEND = "local"


class LocalBrowser:
    def __init__(
        self,
        playwright: Playwright,
        *,
        headless: bool,
        viewport: dict[str, int],
        action_timeout_seconds: float,
        navigation_timeout_seconds: float,
        max_events: int,
    ) -> None:
        self._playwright = playwright
        self._headless = headless
        self._viewport = viewport
        self._driver_options = {
            "action_timeout_seconds": action_timeout_seconds,
            "navigation_timeout_seconds": navigation_timeout_seconds,
            "max_events": max_events,
        }
        self._browser: Browser | None = None
        self._contexts: dict[str, BrowserContext] = {}
        self._lock = asyncio.Lock()

    @property
    def name(self) -> str:
        return BACKEND

    async def _chromium(self) -> Browser:
        async with self._lock:
            if self._browser is None or not self._browser.is_connected():
                self._browser = await self._playwright.chromium.launch(headless=self._headless)
            return self._browser

    async def start(self, *, timeout_seconds: int) -> BackendSession:
        # timeout_seconds is enforced by the session registry here; there is no managed timeout.
        context = await (await self._chromium()).new_context(
            viewport=self._viewport,  # type: ignore[arg-type]
            accept_downloads=False,
            service_workers="block",  # so every request goes through the navigation guard
        )
        await context.new_page()
        session_id = uuid.uuid4().hex
        self._contexts[session_id] = context
        return BackendSession(backend=BACKEND, session_id=session_id, browser_identifier="local-chromium")

    @asynccontextmanager
    async def connect(self, backend: BackendSession, options: ConnectOptions) -> AsyncIterator[PlaywrightDriver]:
        context = self._contexts.get(backend.session_id)
        if context is None:
            raise SessionNotFoundError("This browser is gone (the server restarted). Open a new one with browser_open.")
        driver = PlaywrightDriver(context, options, **self._driver_options)
        await driver.attach()
        try:
            yield driver
        finally:
            await driver.detach()

    async def stop(self, backend: BackendSession) -> None:
        context = self._contexts.pop(backend.session_id, None)
        if context is not None:
            await context.close()

    async def aclose(self) -> None:
        for context in list(self._contexts.values()):
            await context.close()
        self._contexts.clear()
        if self._browser is not None:
            await self._browser.close()
