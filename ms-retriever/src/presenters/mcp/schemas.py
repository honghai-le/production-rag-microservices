"""Structured output of the MCP tools. The SDK turns these models into each tool's output schema."""

from __future__ import annotations

from pydantic import BaseModel, Field

from src.applications.dtos import FaqAnswerDTO
from src.domains import Evidence


class PassageOut(BaseModel):
    chunk_id: str = Field(description="Cite the passage by this id.")
    document_id: str
    document_version: str
    title: str
    text: str
    page: int | None
    source_uri: str
    score: float = Field(description="Rerank relevance, 0 to 1.")
    matched_queries: list[int] = Field(description="Indexes into coverage.")


class CoverageOut(BaseModel):
    query: str
    best_score: float
    sufficient: bool


class SearchResult(BaseModel):
    passages: list[PassageOut]
    coverage: list[CoverageOut]
    sufficient: bool = Field(description="Every query found a passage above the relevance threshold.")
    index_version: str

    @classmethod
    def from_evidence(cls, evidence: Evidence) -> SearchResult:
        return cls(
            passages=[
                PassageOut(
                    chunk_id=p.chunk_id,
                    document_id=p.document_id,
                    document_version=p.document_version,
                    title=p.title,
                    text=p.text,
                    page=p.page,
                    source_uri=p.source_uri,
                    score=p.score,
                    matched_queries=list(p.matched_queries),
                )
                for p in evidence.passages
            ],
            coverage=[
                CoverageOut(query=c.query, best_score=c.best_score, sufficient=c.sufficient) for c in evidence.coverage
            ],
            sufficient=evidence.sufficient,
            index_version=evidence.index_version,
        )


class FaqAnswerOut(BaseModel):
    faq_id: str
    question: str
    answer: str = Field(description="Reviewed text. Show it as it is.")
    faq_version: str

    @classmethod
    def from_dto(cls, dto: FaqAnswerDTO) -> FaqAnswerOut:
        return cls(faq_id=dto.faq_id, question=dto.question, answer=dto.answer, faq_version=dto.faq_version)
