"""Canonical document in, chunks JSONL out. Text, tables and figures each have their own strategy."""

from __future__ import annotations

from typing import Any

from src.applications.dtos import ChunkDocumentRequest, ChunkDocumentResponse
from src.applications.errors import ApplicationError, ChunkingFailedError, InvalidDocumentError
from src.applications.ports import ObjectStoragePort, TokenCounterPort
from src.domains import Chunk, ChunkingConfig, ContentType, chunk_id, context_header, split_into_sections
from src.domains.strategies import figure_text, split_table, split_text

Piece = tuple[ContentType, str, tuple[str, ...], int, int, str | None]


class ChunkDocumentUseCase:
    def __init__(self, storage: ObjectStoragePort, tokens: TokenCounterPort, config: ChunkingConfig) -> None:
        self._storage = storage
        self._tokens = tokens
        self._config = config

    def execute(self, request: ChunkDocumentRequest) -> ChunkDocumentResponse:
        try:
            document = self._storage.read_json(request.document)
            chunks = self.chunk(document)
            self._storage.write_jsonl(request.output, chunks)
        except ApplicationError:
            raise
        except KeyError as exc:
            raise InvalidDocumentError("The document lacks a required field.", detail={"field": str(exc)}) from exc
        except Exception as exc:
            raise ChunkingFailedError("Chunking failed.", detail={"key": request.document.key}, cause=exc) from exc
        return ChunkDocumentResponse(
            output=request.output, chunks=len(chunks), strategy_version=self._config.strategy_version
        )

    def chunk(self, document: dict[str, Any]) -> list[Chunk]:
        meta = document["metadata"]
        chunk_metadata = {
            "title": meta["title"],
            "tenant": meta["tenant"],
            "access_groups": meta["access_groups"],
            "source_uri": f"s3://{document['source']['bucket']}/{document['source']['key']}",
            "language": meta.get("language"),
            "valid_from": meta.get("valid_from"),
            "valid_to": meta.get("valid_to"),
            "strategy_version": self._config.strategy_version,
        }
        pieces: list[Piece] = []
        for section in split_into_sections(document["blocks"]):
            path = section.section_path
            for text, first, last in split_text(section, self._config, self._tokens.count):
                pieces.append((ContentType.TEXT, text, path, first, last, None))
            for block in section.blocks:
                page = block["page"]
                if block["type"] == "table":
                    for text in split_table(block, self._config, self._tokens.count):
                        pieces.append((ContentType.TABLE, text, path, page, page, None))
                elif block["type"] == "figure":
                    pieces.append((ContentType.FIGURE, figure_text(block), path, page, page, block.get("image_uri")))

        # TODO: parent-child mode: one parent chunk per section (up to parent_max_tokens), children point to it.
        return [
            Chunk(
                chunk_id=chunk_id(document["document_id"], content_type, text),
                document_id=document["document_id"],
                document_version=document["document_version"],
                chunk_index=index,
                content_type=content_type,
                text=text,
                context_header=context_header(meta["title"], path),
                section_path=path,
                page_start=first,
                page_end=last,
                token_count=self._tokens.count(text),
                metadata=chunk_metadata,
                image_uri=image_uri,
            )
            for index, (content_type, text, path, first, last, image_uri) in enumerate(pieces)
        ]
