"""Step 5: ms-guardrail scans the whole document before anything is indexed."""

from __future__ import annotations

from src.applications.dtos import CheckContentResponse, VersionContext
from src.applications.errors import ApplicationError, ContentRejectedError, IngestionError
from src.applications.ports import ContentScannerPort, ObjectStoragePort
from src.domains import document_text, text_pieces


class CheckContentUseCase:
    def __init__(self, storage: ObjectStoragePort, scanner: ContentScannerPort, *, piece_chars: int) -> None:
        self._storage = storage
        self._scanner = scanner
        self._piece_chars = piece_chars

    def execute(self, context: VersionContext) -> CheckContentResponse:
        reasons: set[str] = set()
        pii_types: set[str] = set()
        try:
            document = self._storage.read_json(context.derived(context.paths.canonical))
            for piece in text_pieces(document_text(document), self._piece_chars):
                result = self._scanner.scan(context.document_id, piece)
                pii_types.update(result.pii_types)
                if not result.allowed:
                    reasons.update(result.reasons)
        except ApplicationError:
            raise
        except Exception as exc:
            detail = {"document_id": context.document_id}
            raise IngestionError("Content check failed.", detail=detail, cause=exc) from exc
        if reasons:
            raise ContentRejectedError("ms-guardrail rejected the content.", detail={"reasons": sorted(reasons)})
        return CheckContentResponse(allowed=True, pii_types=tuple(sorted(pii_types)))
