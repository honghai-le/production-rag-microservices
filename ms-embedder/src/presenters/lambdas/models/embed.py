from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field, RootModel


class ObjectLocationBody(BaseModel):
    bucket: str
    key: str


class EmbedQueriesEventBody(BaseModel):
    input_type: Literal["search_query"]
    texts: list[str] = Field(..., min_length=1, description="Questions, as ms-chatbot rewrote them.")


class EmbedChunksEventBody(BaseModel):
    input_type: Literal["search_document"]
    chunks: ObjectLocationBody = Field(..., description="Chunks JSONL from ms-chunking.")
    output: ObjectLocationBody = Field(..., description="Where the vectors JSONL is written.")


EmbedEvent = Annotated[EmbedQueriesEventBody | EmbedChunksEventBody, Field(discriminator="input_type")]


class EmbedEventBody(RootModel[EmbedEvent]):
    """Either shape; input_type picks the one to validate against."""


class EmbedQueriesResultBody(BaseModel):
    vectors: list[list[float]]
    model: str
    dimension: int


class EmbedChunksResultBody(BaseModel):
    output: ObjectLocationBody
    embedded: int
    from_cache: int
    model: str
    dimension: int
