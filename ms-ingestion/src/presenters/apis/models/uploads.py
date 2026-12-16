from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class CreateUploadRequestBody(BaseModel):
    """The tenant and the owner come from the token, never from the body."""

    filename: str = Field(..., pattern=r"^[^/\\]{1,255}$", description="File name, without a path.")
    title: str = Field(..., min_length=1, max_length=500)
    access_groups: list[str] = Field(..., min_length=1, description="Groups allowed to retrieve the document.")
    language: str | None = Field(default=None, description="BCP 47 tag; detected when empty.")
    valid_from: datetime | None = None
    valid_to: datetime | None = None
    document_id: str | None = Field(default=None, description="Set to upload a new version of a document.")


class CreateUploadResponseBody(BaseModel):
    upload_id: str
    document_id: str
    upload_url: str = Field(..., description="POST the file here as multipart/form-data.")
    upload_fields: dict[str, str] = Field(..., description="Form fields to send with the file, before it.")
    expires_in: int
