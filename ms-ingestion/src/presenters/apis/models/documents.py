from __future__ import annotations

from pydantic import BaseModel, Field


class DocumentVersionBody(BaseModel):
    version: str
    filename: str
    status: str
    title: str
    access_groups: list[str]
    failure_reason: str | None = None


class DocumentResponseBody(BaseModel):
    document_id: str
    versions: list[DocumentVersionBody]


class RejectRequestBody(BaseModel):
    reason: str = Field(..., min_length=1, max_length=2000)
