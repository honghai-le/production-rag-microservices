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
    """Implements PolicySourcePort and ScopeSourcePort: reloads every refresh_seconds, keeps the last good value.

    A reload that fails, or a new document that does not parse, is logged and the previous version
    stays in force. Only the very first load may fail the caller (and with it the startup).
    """

    def __init__(
        self, loader: DocumentLoader, parse: Callable[[str], T], *, name: str, refresh_seconds: int
    ) -> None:
        self._loader = loader
        self._parse = parse
        self._name = name
        self._refresh_seconds = refresh_seconds
        self._value: T | None = None
        self._loaded_at = 0.0
        self._lock = asyncio.Lock()  # one reload at a time, however many calls arrive

    async def current(self) -> T | None:
        if self._value is not None and time.monotonic() - self._loaded_at < self._refresh_seconds:
            return self._value
        async with self._lock:
            if self._value is None or time.monotonic() - self._loaded_at >= self._refresh_seconds:
                await self._reload()
        return self._value

    async def _reload(self) -> None:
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
        self._loaded_at = time.monotonic()
