"""DOCX with python-docx. Word has no pages in the file: everything is page 1, sections give structure."""

from __future__ import annotations

from pathlib import Path

import docx

from src.domains import PageStats, ParsedContent


class DocxParser:
    def parse(self, path: Path) -> ParsedContent:
        document = docx.Document(str(path))
        content = ParsedContent()
        # TODO: walk the body in order (paragraphs and tables interleaved, via document.element.body);
        # "Heading N" styles -> heading blocks with level; list styles -> list_item; tables -> rows.
        _ = document
        content.pages.append(PageStats(page=1, chars=0, bad_chars=0, image_count=0, image_area_ratio=0.0))
        return content
