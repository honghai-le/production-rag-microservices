"""Clients built once per Lambda execution environment (at the first invocation) and reused after."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from src.applications.ports import FormatParserPort
from src.applications.use_cases import ParseFileUseCase
from src.configs.settings import Settings, get_settings
from src.domains import ConfidenceRules, FileKind
from src.infrastructures.parsers import CsvParser, DocParser, DocxParser, PdfParser, TextParser, XlsParser, XlsxParser
from src.infrastructures.storages import S3ObjectStorage


@dataclass(frozen=True)
class LambdaState:
    settings: Settings
    storage: S3ObjectStorage
    parsers: dict[FileKind, FormatParserPort]


@lru_cache(maxsize=1)
def get_state() -> LambdaState:
    settings = get_settings()
    parsers: dict[FileKind, FormatParserPort] = {
        FileKind.PDF: PdfParser(),
        FileKind.DOCX: DocxParser(),
        FileKind.DOC: DocParser(soffice_path=settings.SOFFICE_PATH, timeout_seconds=settings.SOFFICE_TIMEOUT_SECONDS),
        FileKind.XLSX: XlsxParser(max_rows=settings.MAX_SHEET_ROWS),
        FileKind.XLS: XlsParser(max_rows=settings.MAX_SHEET_ROWS),
        FileKind.CSV: CsvParser(),
        FileKind.TEXT: TextParser(),
    }
    return LambdaState(settings=settings, storage=S3ObjectStorage(region=settings.AWS_REGION), parsers=parsers)


def get_parse_file_use_case(state: LambdaState) -> ParseFileUseCase:
    settings = state.settings
    rules = ConfidenceRules(
        min_chars_per_page=settings.MIN_CHARS_PER_PAGE,
        max_bad_char_ratio=settings.MAX_BAD_CHAR_RATIO,
        max_image_area_ratio=settings.MAX_IMAGE_AREA_RATIO,
    )
    return ParseFileUseCase(state.storage, state.parsers, rules, max_file_bytes=settings.MAX_FILE_MB * 1024 * 1024)
