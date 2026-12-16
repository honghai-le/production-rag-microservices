"""Step 8: chunks joined with their vectors, written to the knowledge index with status staging."""

from __future__ import annotations

from src.applications.dtos import IndexChunksResponse, VersionContext
from src.applications.errors import ApplicationError, IngestionError
from src.applications.ports import IndexWriterPort, ObjectStoragePort
from src.domains import index_document


class IndexChunksUseCase:
    def __init__(self, storage: ObjectStoragePort, index: IndexWriterPort) -> None:
        self._storage = storage
        self._index = index

    def execute(self, context: VersionContext) -> IndexChunksResponse:
        try:
            chunks = self._storage.read_jsonl(context.derived(context.paths.chunks))
            vectors = {
                row["chunk_id"]: row["vector"]
                for row in self._storage.read_jsonl(context.derived(context.paths.embeddings))
            }
            written = self._index.bulk_index(index_document(chunk, vectors[chunk["chunk_id"]]) for chunk in chunks)
        except ApplicationError:
            raise
        except Exception as exc:
            raise IngestionError("Indexing failed.", detail={"document_id": context.document_id}, cause=exc) from exc
        return IndexChunksResponse(indexed=written)
