"""One file in, one canonical document out, plus the pages ms-ocr should read."""

from __future__ import annotations

import tempfile
from pathlib import Path

from src.applications.dtos import ParseFileRequest, ParseFileResponse
from src.applications.errors import ApplicationError, FileTooLargeError, ParseFailedError, UnsupportedFileTypeError
from src.applications.ports import FormatParserPort, ObjectStoragePort
from src.domains import ConfidenceRules, FileKind, detect_kind, page_confidence, pages_for_ocr


class ParseFileUseCase:
    def __init__(
        self,
        storage: ObjectStoragePort,
        parsers: dict[FileKind, FormatParserPort],
        rules: ConfidenceRules,
        *,
        max_file_bytes: int,
    ) -> None:
        self._storage = storage
        self._parsers = parsers
        self._rules = rules
        self._max_file_bytes = max_file_bytes

    def execute(self, request: ParseFileRequest) -> ParseFileResponse:
        try:
            return self._parse(request)
        except ApplicationError:
            raise
        except Exception as exc:
            raise ParseFailedError("Parsing failed.", detail={"document_id": request.document_id}, cause=exc) from exc

    def _parse(self, request: ParseFileRequest) -> ParseFileResponse:
        # /tmp is the only writable place in Lambda; the directory goes away with the request.
        with tempfile.TemporaryDirectory() as workdir:
            path = Path(workdir) / Path(request.filename).name
            size = self._storage.download(request.source, path)
            if size > self._max_file_bytes:
                raise FileTooLargeError("The file is too large.", detail={"bytes": size, "limit": self._max_file_bytes})

            kind = detect_kind(path.read_bytes()[:8], request.filename)
            parser = self._parsers.get(kind) if kind else None
            if kind is None or parser is None:
                raise UnsupportedFileTypeError("No parser for this file.", detail={"filename": request.filename})
            content = parser.parse(path)

        ocr_pages = pages_for_ocr(content.pages, self._rules)
        document = {
            "schema_version": "1.0",
            "document_id": request.document_id,
            "document_version": request.document_version,
            "source": {
                "bucket": request.source.bucket,
                "key": request.source.key,
                "filename": request.filename,
                "kind": kind.value,
            },
            "metadata": request.metadata,
            "pages": [
                {"page": p.page, "label": p.label, "method": "parser", "confidence": page_confidence(p, self._rules)}
                for p in content.pages
            ],
            # Blocks of pages sent to OCR are dropped; ms-ingestion merges the OCR blocks in their place.
            "blocks": [b for b in content.blocks if b["page"] not in ocr_pages],
        }
        self._storage.write_json(request.output, document)
        return ParseFileResponse(
            output=request.output, kind=kind, pages=len(content.pages), pages_for_ocr=tuple(ocr_pages)
        )
