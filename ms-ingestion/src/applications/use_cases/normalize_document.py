"""Step 4: parser and OCR output merged into one canonical document."""

from __future__ import annotations

from src.applications.dtos import NormalizeRequest, NormalizeResponse
from src.applications.errors import ApplicationError, IngestionError
from src.applications.ports import ObjectStoragePort
from src.domains import merge_reader_outputs


class NormalizeDocumentUseCase:
    def __init__(self, storage: ObjectStoragePort) -> None:
        self._storage = storage

    def execute(self, request: NormalizeRequest) -> NormalizeResponse:
        context = request.context
        canonical = context.derived(context.paths.canonical)
        try:
            parsed = self._storage.read_json(context.derived(context.paths.parsed)) if request.parsed else None
            ocr = self._storage.read_json(context.derived(context.paths.ocr)) if request.ocr else None
            document = merge_reader_outputs(parsed, ocr)
            self._storage.write_json(canonical, document)
        except ApplicationError:
            raise
        except Exception as exc:
            detail = {"document_id": context.document_id}
            raise IngestionError("Normalization failed.", detail=detail, cause=exc) from exc
        return NormalizeResponse(canonical=canonical, blocks=len(document["blocks"]))
