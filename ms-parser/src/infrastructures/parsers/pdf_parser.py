"""PDF with a text layer: pypdf for text, pdfplumber for tables and image areas."""

from __future__ import annotations

from pathlib import Path

import pdfplumber
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from src.applications.errors import CorruptFileError
from src.domains import PageStats, ParsedContent


class PdfParser:
    def parse(self, path: Path) -> ParsedContent:
        try:
            reader = PdfReader(path)
        except PdfReadError as exc:
            raise CorruptFileError("The PDF could not be opened.", cause=exc) from exc
        if reader.is_encrypted:
            raise CorruptFileError("The PDF is password protected.")

        content = ParsedContent()
        with pdfplumber.open(path) as pdf:
            for number, (text_page, layout_page) in enumerate(zip(reader.pages, pdf.pages, strict=True), start=1):
                text = text_page.extract_text() or ""
                tables = layout_page.extract_tables()
                page_area = float(layout_page.width * layout_page.height) or 1.0
                image_area = sum(float(i["width"] * i["height"]) for i in layout_page.images)
                content.pages.append(
                    PageStats(
                        page=number,
                        chars=len(text.strip()),
                        bad_chars=text.count("�"),  # TODO: also count private-use code points
                        image_count=len(layout_page.images),
                        image_area_ratio=min(1.0, image_area / page_area),
                    )
                )
                # TODO: headings from font size (pdfplumber chars), paragraphs, and `tables` placed
                # in reading order without repeating their text as paragraphs.
                _ = tables
        return content
