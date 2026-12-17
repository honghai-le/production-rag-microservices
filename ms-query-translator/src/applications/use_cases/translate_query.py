from __future__ import annotations

import logging
import re
from collections.abc import Callable, Mapping
from datetime import date

from src.applications.dtos import SimpleQueryDTO, TranslateQueryRequest, TranslateQueryResponse
from src.applications.errors import (
    ApplicationError,
    ConfigUnavailableError,
    InvalidInputError,
    TranslationModelError,
)
from src.applications.ports import (
    ConversationTurn,
    FaqSourcePort,
    LabeledQuery,
    ScopeSourcePort,
    TranslationModelPort,
    TranslationModelRequest,
)
from src.domains import EMPTY_FAQ, OTHER_TOPIC, FaqEntry, QueryLabel
from src.domains.prompts import PROMPT_VERSION, build_system_prompt

logger = logging.getLogger(__name__)

_SPACES = re.compile(r"\s+")


class TranslateQueryUseCase:
    """One message in, a short list of labeled, standalone queries out.

    The model sees the scope and the FAQ questions, never the FAQ answers. Code checks every value
    it returns: an unknown topic becomes "other", an unknown FAQ id is dropped.
    """

    def __init__(
        self,
        translation_model: TranslationModelPort,
        scope_source: ScopeSourcePort,
        faq_source: FaqSourcePort,
        *,
        max_queries: int,
        history_turns: int,
        today: Callable[[], date] = date.today,
    ) -> None:
        self._model = translation_model
        self._scope_source = scope_source
        self._faq_source = faq_source
        self._max_queries = max_queries
        self._history_turns = history_turns
        self._today = today

    async def execute(self, request: TranslateQueryRequest) -> TranslateQueryResponse:
        message = request.message.strip()
        if not message:
            raise InvalidInputError("Message must not be empty.")

        scope = await self._scope_source.current()
        if scope is None:
            raise ConfigUnavailableError("No assistant scope has been loaded.")
        # Without an FAQ the translator still works: no query gets an faq_id, so everything is searched.
        faq = await self._faq_source.current() or EMPTY_FAQ
        faq_entries = faq.prompt_entries(self._today())

        model_request = TranslationModelRequest(
            system_prompt=build_system_prompt(scope, faq_entries, max_queries=self._max_queries),
            message=message,
            topic_ids=scope.topic_ids(),
            faq_refs=tuple(faq_entries),
            history=tuple(ConversationTurn(t.role, t.content) for t in request.history[-self._history_turns :]),
            has_attachments=request.has_attachments,
        )
        try:
            result = await self._model.translate(model_request)
        except TranslationModelError:
            # Safe fallback: ms-routing's reasoning tier looks at it; it is never answered on a guess.
            logger.warning("Translation failed, falling back to unclear: interaction_id=%s", request.interaction_id)
            return TranslateQueryResponse(
                queries=(SimpleQueryDTO(query=message, label=QueryLabel.UNCLEAR, needs_reasoning=True),),
                model=self._model.model_id,
                prompt_version=PROMPT_VERSION,
                scope_version=scope.version,
                faq_version=faq.version,
                fallback_used=True,
            )
        except ApplicationError:
            raise
        except Exception as exc:  # pragma: no cover - defensive boundary protection
            raise TranslationModelError("Translation model failed.", cause=exc) from exc

        topic_ids = set(scope.topic_ids())
        queries: list[SimpleQueryDTO] = []
        seen: set[str] = set()
        for labeled in result.queries:
            dto = self._to_dto(labeled, topic_ids, faq_entries, request.interaction_id)
            key = _SPACES.sub(" ", dto.query).casefold() if dto else ""
            if dto is None or key in seen:
                continue
            seen.add(key)
            queries.append(dto)
        if not queries:
            queries.append(SimpleQueryDTO(query=message, label=QueryLabel.UNCLEAR, needs_reasoning=True))
        return TranslateQueryResponse(
            queries=tuple(queries[: self._max_queries]),
            model=result.model,
            prompt_version=PROMPT_VERSION,
            scope_version=scope.version,
            faq_version=faq.version,
        )

    @staticmethod
    def _to_dto(
        labeled: LabeledQuery, topic_ids: set[str], faq_entries: Mapping[str, FaqEntry], interaction_id: str
    ) -> SimpleQueryDTO | None:
        text = labeled.query.strip()
        if not text:
            return None

        topic = labeled.topic
        if topic not in topic_ids:
            logger.warning("Unknown topic %r, using other: interaction_id=%s", topic, interaction_id)
            topic = OTHER_TOPIC

        faq_id = faq_question = None
        if labeled.faq_ref:
            entry = faq_entries.get(labeled.faq_ref)
            if entry is None:
                logger.warning("Unknown FAQ id %r dropped: interaction_id=%s", labeled.faq_ref, interaction_id)
            elif labeled.label is not QueryLabel.KNOWLEDGE_QUESTION:
                # An FAQ answers questions only; on any other label the match is a model mistake.
                logger.warning("FAQ id on a %s query dropped: interaction_id=%s", labeled.label, interaction_id)
            else:
                faq_id, faq_question = entry.entry_id, entry.question

        hints = tuple(dict.fromkeys(labeled.reasoning_hints))  # unique, in order
        return SimpleQueryDTO(
            query=text,
            label=labeled.label,
            topic=topic,
            needs_reasoning=labeled.needs_reasoning or bool(hints),
            reasoning_hints=hints,
            faq_id=faq_id,
            faq_question=faq_question,
            language=labeled.language,
        )
