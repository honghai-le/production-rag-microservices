"""XLSX with openpyxl and XLS with xlrd. One page per sheet, one table block per sheet."""

from __future__ import annotations

from pathlib import Path

import openpyxl
import xlrd

from src.domains import ParsedContent


class XlsxParser:
    def __init__(self, *, max_rows: int) -> None:
        self._max_rows = max_rows

    def parse(self, path: Path) -> ParsedContent:
        # read_only for memory; data_only for cached values instead of formulas.
        # Note: read_only mode does not expose merged cells; load normally if they matter.
        workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
        content = ParsedContent()
        # TODO: per sheet: skip hidden sheets, trim empty rows and columns, detect header rows,
        # stop at max_rows, add a table block with sheet=<name> and a PageStats with label=<name>.
        workbook.close()
        return content


class XlsParser:
    def __init__(self, *, max_rows: int) -> None:
        self._max_rows = max_rows

    def parse(self, path: Path) -> ParsedContent:
        book = xlrd.open_workbook(str(path))
        content = ParsedContent()
        # TODO: same as XlsxParser, with book.sheets() and sheet.row_values(); dates via xlrd.xldate.
        _ = book
        return content
