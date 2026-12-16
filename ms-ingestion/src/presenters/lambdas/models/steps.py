"""The state machine's JSON (statemachine/ingestion.asl.json). Each step receives the whole state and reads
the fields it needs; unknown fields (results of earlier steps) are ignored."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class ObjectLocationBody(BaseModel):
    bucket: str
    key: str


class WorkflowStartBody(BaseModel):
    upload_id: str
    document_id: str
    version: str
    filename: str


class MetadataBody(BaseModel):
    title: str
    tenant: str
    access_groups: list[str]
    owner: str
    language: str | None = None
    valid_from: str | None = None
    valid_to: str | None = None


class BucketsBody(BaseModel):
    raw: str
    derived: str


class PathsBody(BaseModel):
    raw: str
    parsed: str
    ocr: str
    canonical: str
    chunks: str
    embeddings: str


class VersionContextBody(WorkflowStartBody):
    """RegisterVersion's output, with ResultPath "$": it becomes the state the later steps read."""

    duplicate: bool
    reader: Literal["parser", "ocr"]
    metadata: MetadataBody
    buckets: BucketsBody
    paths: PathsBody


class NormalizeEventBody(VersionContextBody):
    parsed: dict[str, Any] | None = Field(default=None, description="The Parse state's result, if it ran.")
    ocr: dict[str, Any] | None = Field(default=None, description="An OCR state's result, if one ran.")


class StepErrorBody(BaseModel):
    """What a Catch puts at $.error."""

    error: str = Field(alias="Error")  # the error's class name
    cause: str | None = Field(default=None, alias="Cause")


class MarkFailedEventBody(BaseModel):
    document_id: str
    version: str
    error: StepErrorBody | None = None


class NormalizeResultBody(BaseModel):
    canonical: ObjectLocationBody
    blocks: int


class CheckContentResultBody(BaseModel):
    allowed: bool
    pii_types: list[str]


class IndexChunksResultBody(BaseModel):
    indexed: int


class StatusResultBody(BaseModel):
    status: str
