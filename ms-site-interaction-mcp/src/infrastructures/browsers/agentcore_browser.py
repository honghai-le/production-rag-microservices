"""BrowserPort on Amazon Bedrock AgentCore Browser: each session is an isolated, managed Chrome.

The browser is a custom browser (CfnBrowserCustom in infra): its network settings, recording and
Chrome policies (no password manager, no autofill) come from there. This service never holds a live
connection between tool calls. Each call asks AgentCore for a signed WebSocket URL for the session,
attaches over CDP, acts, and detaches; the browser keeps running until it is stopped or reaches the
timeout given when it started.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from bedrock_agentcore.tools.browser_client import BrowserClient
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import Playwright

from src.applications.errors import BrowserError, SessionNotFoundError
from src.applications.ports import ConnectOptions
from src.domains import BackendSession

from .playwright_driver import PlaywrightDriver

logger = logging.getLogger(__name__)

BACKEND = "agentcore"


class AgentCoreBrowser:
    def __init__(
        self,
        playwright: Playwright,
        *,
        region: str,
        browser_identifier: str,
        viewport: dict[str, int],
        connect_timeout_seconds: float,
        action_timeout_seconds: float,
        navigation_timeout_seconds: float,
        max_events: int,
    ) -> None:
        self._playwright = playwright
        self._region = region
        self._identifier = browser_identifier
        self._viewport = viewport
        self._connect_ms = connect_timeout_seconds * 1000
        self._driver_options = {
            "action_timeout_seconds": action_timeout_seconds,
            "navigation_timeout_seconds": navigation_timeout_seconds,
            "max_events": max_events,
        }

    @property
    def name(self) -> str:
        return BACKEND

    async def start(self, *, timeout_seconds: int) -> BackendSession:
        client = BrowserClient(region=self._region)
        try:
            session_id = await asyncio.to_thread(
                client.start,
                identifier=self._identifier,
                name=f"mcp-{uuid.uuid4().hex[:12]}",
                session_timeout_seconds=timeout_seconds,  # always given: the SDK default may differ from the docs
                viewport=self._viewport,
            )
        except Exception as exc:  # botocore raises several unrelated types here
            raise BrowserError("A browser could not be started. Try again in a minute.", cause=exc) from exc
        return BackendSession(backend=BACKEND, session_id=str(session_id), browser_identifier=self._identifier)

    def _client(self, backend: BackendSession) -> BrowserClient:
        # A client for an existing session: generate_ws_headers() then signs a URL for it, no new start.
        client = BrowserClient(region=self._region)
        client.identifier = backend.browser_identifier
        client.session_id = backend.session_id
        return client

    @asynccontextmanager
    async def connect(self, backend: BackendSession, options: ConnectOptions) -> AsyncIterator[PlaywrightDriver]:
        try:
            ws_url, headers = await asyncio.to_thread(self._client(backend).generate_ws_headers)
            browser = await self._playwright.chromium.connect_over_cdp(
                ws_url, headers=headers, timeout=self._connect_ms
            )
        except PlaywrightError as exc:
            # A stopped or timed-out session refuses the connection.
            raise SessionNotFoundError(
                "This browser has stopped (it may have reached its time limit). Open a new one with browser_open.",
                cause=exc,
            ) from exc
        except Exception as exc:
            raise BrowserError("The browser could not be reached. Try again.", cause=exc) from exc
        try:
            if not browser.contexts:
                raise BrowserError("The browser has no open window. Close it and open a new one.")
            # The session's own context: never a new one, which would be thrown away on disconnect.
            driver = PlaywrightDriver(browser.contexts[0], options, **self._driver_options)
            await driver.attach()
            try:
                yield driver
            finally:
                await driver.detach()
        finally:
            # Over CDP this disconnects; the remote browser and its pages keep running.
            await browser.close()

    async def stop(self, backend: BackendSession) -> None:
        try:
            await asyncio.to_thread(self._client(backend).stop)
        except Exception:
            logger.warning("Stopping AgentCore browser session %s failed", backend.session_id, exc_info=True)

    async def aclose(self) -> None:
        """Nothing to release: sessions outlive the task and stop by timeout or browser_close."""
