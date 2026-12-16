"""Read the requested pages of one file: Claude first, Textract for a page Claude fails on."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor

from src.applications.dtos import ProcessFileRequest, ProcessFileResponse
from src.applications.errors import ApplicationError, OcrFailedError, UnsupportedFileTypeError, VisionModelError
from src.applications.ports import FallbackOcrPort, ObjectStoragePort, PageLoaderPort, VisionModelPort
from src.domains import OcrPage, PageImage, ReadMethod, detect_media_type, markdown_to_blocks
from src.domains.prompts import PROMPT_VERSION

logger = logging.getLogger(__name__)

CLAUDE_CONFIDENCE = 0.9
FALLBACK_CONFIDENCE = 0.6


class ProcessFileUseCase:
    def __init__(
        self,
        storage: ObjectStoragePort,
        loader: PageLoaderPort,
        vision: VisionModelPort,
        fallback: FallbackOcrPort | None,
        *,
        page_concurrency: int,
    ) -> None:
        self._storage = storage
        self._loader = loader
        self._vision = vision
        self._fallback = fallback
        self._page_concurrency = page_concurrency

    def execute(self, request: ProcessFileRequest) -> ProcessFileResponse:
        try:
            return self._process(request)
        except ApplicationError:
            raise
        except Exception as exc:
            raise OcrFailedError("OCR failed.", detail={"document_id": request.document_id}, cause=exc) from exc

    def _process(self, request: ProcessFileRequest) -> ProcessFileResponse:
        data = self._storage.read(request.source)
        media_type = detect_media_type(data[:8])
        if media_type is None:
            raise UnsupportedFileTypeError("Only PDF, PNG, JPEG and TIFF files are read by OCR.")
        images = self._loader.load(data, media_type, request.pages)

        # The SDK client is thread-safe; pages are read in parallel, in page order.
        with ThreadPoolExecutor(max_workers=self._page_concurrency) as pool:
            pages = list(pool.map(self._read, images))

        self._storage.write_json(
            request.output,
            {
                "document_id": request.document_id,
                "document_version": request.document_version,
                "reader": {"service": "ms-ocr", "model": self._vision.model_id, "prompt_version": PROMPT_VERSION},
                "pages": [{"page": p.page, "method": p.method.value, "confidence": p.confidence} for p in pages],
                "blocks": [block for p in pages for block in p.blocks],
            },
        )
        methods = {p.method for p in pages}
        return ProcessFileResponse(
            output=request.output,
            pages=len(pages),
            method=methods.pop() if len(methods) == 1 else ReadMethod.MIXED,
            model=self._vision.model_id,
            prompt_version=PROMPT_VERSION,
        )

    def _read(self, image: PageImage) -> OcrPage:
        try:
            markdown, method, confidence = self._vision.read_page(image), ReadMethod.CLAUDE, CLAUDE_CONFIDENCE
        except VisionModelError:
            if self._fallback is None:
                raise
            logger.warning("Claude failed on page %s, using the fallback", image.page)
            markdown, method, confidence = self._fallback.read_page(image), ReadMethod.TEXTRACT, FALLBACK_CONFIDENCE
        # TODO: block numbering that is unique across pages.
        blocks = markdown_to_blocks(markdown, page=image.page, first_block_number=image.page * 1000)
        return OcrPage(page=image.page, method=method, confidence=confidence, blocks=blocks)
