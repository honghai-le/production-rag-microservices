from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from typing import Protocol

from src.applications.errors import ApplicationError

logger = logging.getLogger(__name__)


class DocumentLoader(Protocol):
    async def load(self) -> str | None:
        """The document's text, or None when it has not changed."""


class Versioned(Protocol):
    @property
    def version(self) -> str: ...


class RefreshingSource[T: Versioned]:
    """Implements the config source ports: reloads every refresh_seconds, keeps the last good value.

    A reload that fails, or a new document that does not parse, is logged and the previous version
    stays in force. While nothing has loaded yet, a failed load raises to its caller (the startup, for
    the policy and the scope), and the next try waits refresh_seconds too, so an optional document that
    is unavailable (the feature flags) does not cost an AppConfig call on every turn.
    """

    def __init__(
        self, loader: DocumentLoader, parse: Callable[[str], T], *, name: str, refresh_seconds: int
    ) -> None:
        self._loader = loader
        self._parse = parse
        self._name = name
        self._refresh_seconds = refresh_seconds
        self._value: T | None = None
        self._tried_at: float | None = None  # the last load, good or failed
        self._lock = asyncio.Lock()  # one reload at a time, however many calls arrive

    async def current(self) -> T | None:
        if self._fresh():
            return self._value
        async with self._lock:
            if not self._fresh():
                await self._reload()
        return self._value

    def _fresh(self) -> bool:
        return self._tried_at is not None and time.monotonic() - self._tried_at < self._refresh_seconds

    async def _reload(self) -> None:
        self._tried_at = time.monotonic()
        try:
            text = await self._loader.load()
            if text is not None:
                value = self._parse(text)
                if self._value is None or value.version != self._value.version:
                    logger.info("Loaded %s version %s", self._name, value.version)
                self._value = value
        except ApplicationError:
            if self._value is None:
                raise
            logger.exception("Reload of the %s failed, keeping version %s", self._name, self._value.version)
