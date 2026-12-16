"""CSV, TXT and MD with the standard library. Encoding is detected, never assumed."""

from __future__ import annotations

import csv
import io
from pathlib import Path

from charset_normalizer import from_bytes

from src.domains import PageStats, ParsedContent


def read_text(path: Path) -> str:
    best = from_bytes(path.read_bytes()).best()
    return str(best) if best is not None else path.read_text(encoding="utf-8", errors="replace")


def _stats(text: str) -> PageStats:
    return PageStats(page=1, chars=len(text), bad_chars=text.count("�"), image_count=0, image_area_ratio=0.0)


class CsvParser:
    def parse(self, path: Path) -> ParsedContent:
        text = read_text(path)
        dialect = csv.Sniffer().sniff(text[:4096])
        rows = list(csv.reader(io.StringIO(text), dialect))
        return ParsedContent(
            blocks=[{"block_id": "b1", "type": "table", "page": 1, "rows": rows, "header_rows": 1}],
            pages=[_stats(text)],
        )


class TextParser:
    def parse(self, path: Path) -> ParsedContent:
        text = read_text(path)
        # TODO: Markdown headings (#) -> heading blocks; blank lines split paragraphs.
        return ParsedContent(
            blocks=[{"block_id": "b1", "type": "paragraph", "page": 1, "text": text}],
            pages=[_stats(text)],
        )
