from __future__ import annotations

import asyncio
import logging
import time
from typing import Protocol

from src.applications.errors import ApplicationError
from src.domains import Policy

logger = logging.getLogger(__name__)


class PolicyLoader(Protocol):
    async def load(self) -> Policy | None:
        """A freshly loaded policy, or None when it has not changed."""


class RefreshingPolicySource:
    """Implements PolicySourcePort: reloads every refresh_seconds and keeps the last good policy."""

    def __init__(self, loader: PolicyLoader, *, refresh_seconds: int) -> None:
        self._loader = loader
        self._refresh_seconds = refresh_seconds
        self._policy: Policy | None = None
        self._loaded_at = 0.0
        self._lock = asyncio.Lock()  # one reload at a time, however many calls arrive

    async def current(self) -> Policy | None:
        if self._policy is not None and time.monotonic() - self._loaded_at < self._refresh_seconds:
            return self._policy
        async with self._lock:
            if self._policy is None or time.monotonic() - self._loaded_at >= self._refresh_seconds:
                await self._reload()
        return self._policy

    async def _reload(self) -> None:
        try:
            policy = await self._loader.load()
        except ApplicationError:
            if self._policy is None:
                raise
            logger.exception("Policy reload failed, keeping version %s", self._policy.version)
        else:
            if policy is not None:
                self._policy = policy
        self._loaded_at = time.monotonic()
