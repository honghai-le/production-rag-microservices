"""Legacy .doc: convert to .docx with LibreOffice headless, then parse as DOCX."""

from __future__ import annotations

import subprocess
from pathlib import Path

from src.applications.errors import ConversionError
from src.domains import ParsedContent

from .docx_parser import DocxParser


class DocParser:
    def __init__(self, *, soffice_path: str, timeout_seconds: int) -> None:
        self._soffice = soffice_path
        self._timeout = timeout_seconds
        self._docx = DocxParser()

    def parse(self, path: Path) -> ParsedContent:
        command = [
            self._soffice, "--headless", "--norestore", "--convert-to", "docx", "--outdir", str(path.parent), str(path)
        ]
        try:
            subprocess.run(command, check=True, capture_output=True, timeout=self._timeout)
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            raise ConversionError("LibreOffice could not convert the .doc file.", cause=exc) from exc
        return self._docx.parse(path.with_suffix(".docx"))
