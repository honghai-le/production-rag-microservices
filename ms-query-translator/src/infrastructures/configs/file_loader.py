from __future__ import annotations

import asyncio
import os

from src.applications.errors import InvalidConfigError


class FileDocumentLoader:
    """A bundled YAML file (config/ is copied into the image): local runs, tests, and the FAQ for now."""

    def __init__(self, path: str) -> None:
        self._path = path
        self._mtime: float | None = None

    async def load(self) -> str | None:
        """The file's text, or None when it has not changed since the last load."""
        return await asyncio.to_thread(self._load)

    def _load(self) -> str | None:
        try:
            mtime = os.stat(self._path).st_mtime
            if mtime == self._mtime:
                return None
            with open(self._path, encoding="utf-8") as file:
                text = file.read()
        except OSError as exc:
            raise InvalidConfigError(f"Config file {self._path} could not be read.", cause=exc) from exc
        self._mtime = mtime
        return text
