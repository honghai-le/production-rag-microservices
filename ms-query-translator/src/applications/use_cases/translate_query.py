from __future__ import annotations

import logging

from src.applications.dtos import SimpleQueryDTO, TranslateQueryRequest, TranslateQueryResponse
from src.applications.errors import ApplicationError, InvalidInputError, TranslationModelError
from src.applications.ports import ConversationTurn, TranslationModelPort, TranslationModelRequest
from src.domains import QueryLabel
from src.domains.prompts import PROMPT_VERSION, TRANSLATION_SYSTEM_PROMPT

logger = logging.getLogger(__name__)


class TranslateQueryUseCase:
    """One message in, a short list of labeled, standalone queries out."""

    def __init__(self, translation_model: TranslationModelPort, *, max_queries: int, history_turns: int) -> None:
        self._model = translation_model
        self._max_queries = max_queries
        self._history_turns = history_turns

    async def execute(self, request: TranslateQueryRequest) -> TranslateQueryResponse:
        message = request.message.strip()
        if not message:
            raise InvalidInputError("Message must not be empty.")

        model_request = TranslationModelRequest(
            system_prompt=TRANSLATION_SYSTEM_PROMPT.format(max_queries=self._max_queries),
            message=message,
            history=tuple(ConversationTurn(t.role, t.content) for t in request.history[-self._history_turns :]),
            has_attachments=request.has_attachments,
        )
        try:
            result = await self._model.translate(model_request)
        except TranslationModelError:
            # Safe fallback: routing turns "unclear" into a clarifying question, never a guess.
            logger.warning("Translation failed, falling back to unclear: interaction_id=%s", request.interaction_id)
            return TranslateQueryResponse(
                queries=(SimpleQueryDTO(query=message, label=QueryLabel.UNCLEAR),),
                model=self._model.model_id,
                prompt_version=PROMPT_VERSION,
                fallback_used=True,
            )
        except ApplicationError:
            raise
        except Exception as exc:  # pragma: no cover - defensive boundary protection
            raise TranslationModelError("Translation model failed.", cause=exc) from exc

        # TODO: drop empty queries and duplicates before capping.
        queries = tuple(SimpleQueryDTO(q.query, q.label, q.language) for q in result.queries[: self._max_queries])
        return TranslateQueryResponse(queries=queries, model=result.model, prompt_version=PROMPT_VERSION)
