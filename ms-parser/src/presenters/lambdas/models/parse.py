from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ObjectLocationBody(BaseModel):
    bucket: str
    key: str


class SourceBody(ObjectLocationBody):
    filename: str = Field(..., description="Name as uploaded; its extension helps detect the kind.")


class ParseEventBody(BaseModel):
    document_id: str
    document_version: str
    source: SourceBody
    output: ObjectLocationBody = Field(..., description="Where the canonical document JSON is written.")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Copied into the canonical document.")


class ParseResultBody(BaseModel):
    output: ObjectLocationBody
    kind: str
    pages: int
    pages_for_ocr: list[int] = Field(..., description="Pages the state machine sends to ms-ocr.")
