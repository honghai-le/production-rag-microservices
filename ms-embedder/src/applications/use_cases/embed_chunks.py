"""At ingestion: every chunk of one document version, cached by chunk id."""

from __future__ import annotations

from src.applications.dtos import EmbedChunksRequest, EmbedChunksResponse
from src.applications.errors import ApplicationError, EmbeddingFailedError
from src.applications.ports import EmbeddingCachePort, EmbeddingModelPort, ObjectStoragePort
from src.domains import Embedding, EmbeddingInput, InputType, batches, embedding_text


class EmbedChunksUseCase:
    def __init__(
        self,
        model: EmbeddingModelPort,
        cache: EmbeddingCachePort | None,
        storage: ObjectStoragePort,
        *,
        batch_size: int,
    ) -> None:
        self._model = model
        self._cache = cache
        self._storage = storage
        self._batch_size = batch_size

    def execute(self, request: EmbedChunksRequest) -> EmbedChunksResponse:
        try:
            return self._embed(request)
        except ApplicationError:
            raise
        except Exception as exc:
            detail = {"key": request.chunks.key}
            raise EmbeddingFailedError("Chunk embedding failed.", detail=detail, cause=exc) from exc

    def _embed(self, request: EmbedChunksRequest) -> EmbedChunksResponse:
        chunks = self._storage.read_jsonl(request.chunks)
        inputs = [
            EmbeddingInput(key=c["chunk_id"], text=embedding_text(c), image_uri=c.get("image_uri")) for c in chunks
        ]

        cached = self._cache.get_many([i.key for i in inputs]) if self._cache else {}
        missing = [i for i in inputs if i.key not in cached]

        fresh: list[Embedding] = []
        for batch in batches(missing, self._batch_size):
            fresh.extend(self._model.embed(batch, InputType.SEARCH_DOCUMENT))
        if self._cache:
            self._cache.put_many(fresh)

        vectors = {**cached, **{e.key: e.vector for e in fresh}}
        self._storage.write_jsonl(request.output, ({"chunk_id": i.key, "vector": vectors[i.key]} for i in inputs))
        return EmbedChunksResponse(
            output=request.output,
            embedded=len(fresh),
            from_cache=len(inputs) - len(missing),
            model=self._model.model_id,
            dimension=self._model.dimension,
        )
