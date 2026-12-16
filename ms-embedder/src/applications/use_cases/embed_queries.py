"""On the chat path: small, synchronous, no cache (queries rarely repeat word for word)."""

from __future__ import annotations

from src.applications.dtos import EmbedQueriesRequest, EmbedQueriesResponse
from src.applications.errors import ApplicationError, EmbeddingFailedError, InvalidInputError
from src.applications.ports import EmbeddingModelPort
from src.domains import EmbeddingInput, InputType


class EmbedQueriesUseCase:
    def __init__(self, model: EmbeddingModelPort, *, max_texts: int) -> None:
        self._model = model
        self._max_texts = max_texts

    def execute(self, request: EmbedQueriesRequest) -> EmbedQueriesResponse:
        if not request.texts or len(request.texts) > self._max_texts:
            raise InvalidInputError("Send between 1 and MAX_QUERY_TEXTS texts.", detail={"max": self._max_texts})
        inputs = [EmbeddingInput(key=str(i), text=text) for i, text in enumerate(request.texts)]
        try:
            embeddings = self._model.embed(inputs, InputType.SEARCH_QUERY)
        except ApplicationError:
            raise
        except Exception as exc:
            raise EmbeddingFailedError("Query embedding failed.", cause=exc) from exc
        return EmbedQueriesResponse(
            vectors=tuple(e.vector for e in embeddings), model=self._model.model_id, dimension=self._model.dimension
        )
