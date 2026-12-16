from __future__ import annotations

from pathlib import Path
from typing import Protocol

from src.domains import ParsedContent


class FormatParserPort(Protocol):
    def parse(self, path: Path) -> ParsedContent:
        """Raise CorruptFileError when the library cannot open the file."""
