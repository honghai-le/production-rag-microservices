from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ObjectLocationBody(BaseModel):
    bucket: str
    key: str


class OcrEventBody(BaseModel):
    document_id: str
    document_version: str
    source: ObjectLocationBody
    output: ObjectLocationBody = Field(..., description="Where the canonical document JSON is written.")
    pages: list[int] = Field(default_factory=list, description="1-based page numbers; empty means every page.")


class OcrResultBody(BaseModel):
    output: ObjectLocationBody
    pages: int
    method: Literal["claude", "textract", "mixed"]
    model: str
    prompt_version: str
