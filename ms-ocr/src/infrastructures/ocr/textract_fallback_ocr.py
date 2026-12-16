"""FallbackOcrPort adapter: Amazon Textract (text, tables, layout) for a page Claude cannot read."""

from __future__ import annotations

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from src.applications.errors import DependencyUnavailableError
from src.domains import PageImage


class TextractFallbackOcr:
    def __init__(self, *, region: str) -> None:
        self._textract = boto3.client("textract", region_name=region)

    def read_page(self, image: PageImage) -> str:
        try:
            response = self._textract.analyze_document(
                Document={"Bytes": image.data}, FeatureTypes=["TABLES", "LAYOUT"]
            )
        except (BotoCoreError, ClientError) as exc:
            raise DependencyUnavailableError("Textract failed.", detail={"page": image.page}, cause=exc) from exc
        # TODO: LAYOUT blocks -> headings and paragraphs in reading order; TABLE/CELL blocks -> Markdown tables.
        raise NotImplementedError(response)
