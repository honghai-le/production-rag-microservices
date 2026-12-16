"""One function, two event shapes, told apart by input_type:

- search_query: {"texts": [...]} -> {"vectors": [...]}. ms-chatbot, a synchronous Lambda invoke.
- search_document: {"chunks": loc, "output": loc} -> counts. The ms-ingestion state machine.
"""

from __future__ import annotations

from typing import Any

from src.applications.dtos import EmbedChunksRequest, EmbedQueriesRequest
from src.domains import ObjectLocation
from src.presenters.lambdas.dependencies import get_embed_chunks_use_case, get_embed_queries_use_case, get_state
from src.presenters.lambdas.exception_handling import LambdaEvent, parse_event
from src.presenters.lambdas.models import (
    EmbedChunksEventBody,
    EmbedChunksResultBody,
    EmbedEventBody,
    EmbedQueriesResultBody,
    ObjectLocationBody,
)


def handle_embed(event: LambdaEvent, context: Any) -> dict[str, Any]:
    body = parse_event(EmbedEventBody, event).root
    state = get_state()

    if isinstance(body, EmbedChunksEventBody):
        chunks = get_embed_chunks_use_case(state).execute(
            EmbedChunksRequest(
                chunks=ObjectLocation(bucket=body.chunks.bucket, key=body.chunks.key),
                output=ObjectLocation(bucket=body.output.bucket, key=body.output.key),
            )
        )
        return EmbedChunksResultBody(
            output=ObjectLocationBody(bucket=chunks.output.bucket, key=chunks.output.key),
            embedded=chunks.embedded,
            from_cache=chunks.from_cache,
            model=chunks.model,
            dimension=chunks.dimension,
        ).model_dump()

    queries = get_embed_queries_use_case(state).execute(EmbedQueriesRequest(texts=tuple(body.texts)))
    return EmbedQueriesResultBody(
        vectors=list(queries.vectors), model=queries.model, dimension=queries.dimension
    ).model_dump()
