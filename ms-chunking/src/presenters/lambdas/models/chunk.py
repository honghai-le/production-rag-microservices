from __future__ import annotations

from pydantic import BaseModel, Field


class ObjectLocationBody(BaseModel):
    bucket: str
    key: str


class ChunkEventBody(BaseModel):
    document: ObjectLocationBody = Field(..., description="Canonical document JSON.")
    output: ObjectLocationBody = Field(..., description="Where the chunks JSONL is written.")


class ChunkResultBody(BaseModel):
    output: ObjectLocationBody
    chunks: int
    strategy_version: str
