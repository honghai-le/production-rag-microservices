from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from anthropic.lib.bedrock import AsyncAnthropicBedrockMantle
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pymongo import AsyncMongoClient

from src.configs.settings import get_settings
from src.infrastructures.auth import JwtVerifier
from src.infrastructures.aws import read_secret_field
from src.infrastructures.cases import EventBridgeCaseIntake
from src.infrastructures.grpc_clients import (
    GrpcGuardrailClient,
    GrpcOrchestratorClient,
    GrpcQueryTranslatorClient,
    GrpcRetrieverClient,
    GrpcRoutingClient,
    GrpcValidatorClient,
)
from src.infrastructures.llms import ClaudeAnswerModel
from src.infrastructures.stores import DocumentDbAnswerCache, DocumentDbConversationStore, DocumentDbEventLog
from src.presenters.apis.exception_handlers import register_exception_handlers
from src.presenters.apis.middlewares import request_id_middleware
from src.presenters.apis.routes import chat_router, conversations_router, feedback_router, health_router


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Long-lived clients, built once per process and shared by every request."""
    settings = get_settings()

    # Internal services: one gRPC channel each (HTTP/2, multiplexed).
    timeout, max_bytes = settings.GRPC_TIMEOUT_SECONDS, settings.GRPC_MAX_MESSAGE_BYTES
    guardrail = GrpcGuardrailClient(settings.GUARDRAIL_TARGET, timeout=timeout, max_message_bytes=max_bytes)
    # The planner: the translator and the router (split), or the orchestrator alone.
    translator: GrpcQueryTranslatorClient | None = None
    routing: GrpcRoutingClient | None = None
    orchestrator: GrpcOrchestratorClient | None = None
    if settings.PLANNER_MODE == "orchestrator":
        orchestrator = GrpcOrchestratorClient(
            settings.ORCHESTRATOR_TARGET, timeout=settings.ORCHESTRATOR_TIMEOUT_SECONDS, max_message_bytes=max_bytes
        )
    else:
        translator = GrpcQueryTranslatorClient(
            settings.QUERY_TRANSLATOR_TARGET, timeout=timeout, max_message_bytes=max_bytes
        )
        routing = GrpcRoutingClient(
            settings.ROUTING_TARGET, timeout=settings.ROUTING_TIMEOUT_SECONDS, max_message_bytes=max_bytes
        )
    retriever = GrpcRetrieverClient(
        settings.RETRIEVER_TARGET, timeout=settings.RETRIEVE_TIMEOUT_SECONDS, max_message_bytes=max_bytes
    )
    validator = GrpcValidatorClient(
        settings.VALIDATOR_TARGET,
        timeout=timeout,
        check_answer_timeout=settings.CHECK_ANSWER_TIMEOUT_SECONDS,
        max_message_bytes=max_bytes,
    )

    # State in DocumentDB: TLS on, and no retryable writes (not supported).
    mongo_uri = await read_secret_field(settings.MONGO_URI_SECRET_ID, "uri", region=settings.AWS_REGION)
    mongo_client: AsyncMongoClient[dict[str, Any]] = AsyncMongoClient(mongo_uri, tls=True, retryWrites=False)
    conversation_store = DocumentDbConversationStore(mongo_client, database=settings.MONGO_DATABASE)
    event_log = DocumentDbEventLog(mongo_client, database=settings.MONGO_DATABASE)
    answer_cache = DocumentDbAnswerCache(
        mongo_client, database=settings.MONGO_DATABASE, ttl_seconds=settings.ANSWER_CACHE_TTL_SECONDS
    )
    await asyncio.gather(conversation_store.ensure_indexes(), event_log.ensure_indexes(), answer_cache.ensure_indexes())

    claude_client = AsyncAnthropicBedrockMantle(
        aws_region=settings.AWS_REGION,
        max_retries=settings.MAX_RETRIES,
        timeout=settings.ANSWER_TIMEOUT_SECONDS,
    )

    app.state.guardrail = guardrail
    app.state.query_translator = translator
    app.state.routing = routing
    app.state.orchestrator = orchestrator
    app.state.retriever = retriever
    app.state.validator = validator
    app.state.conversation_store = conversation_store
    app.state.event_log = event_log
    app.state.answer_cache = answer_cache
    app.state.case_intake = EventBridgeCaseIntake(settings.CASE_EVENT_BUS, region=settings.AWS_REGION)
    app.state.answer_model = ClaudeAnswerModel(
        claude_client,
        model_id=settings.ANSWER_MODEL_ID,
        effort=settings.ANSWER_EFFORT,
        max_tokens=settings.ANSWER_MAX_TOKENS,
    )
    app.state.token_verifier = JwtVerifier(
        jwks_url=settings.JWT_JWKS_URL, issuer=settings.JWT_ISSUER, audience=settings.JWT_AUDIENCE
    )
    try:
        yield
    finally:
        await asyncio.gather(
            guardrail.close(),
            *(client.close() for client in (translator, routing, orchestrator) if client is not None),
            retriever.close(),
            validator.close(),
            claude_client.close(),
            mongo_client.close(),
        )


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(level=settings.LOG_LEVEL.upper())

    app = FastAPI(
        title=settings.APP_NAME,
        root_path=settings.ROOT_PATH,
        lifespan=lifespan,
    )

    app.middleware("http")(request_id_middleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID", "X-Interaction-ID"],
    )

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(chat_router, prefix=settings.API_PREFIX)
    app.include_router(conversations_router, prefix=settings.API_PREFIX)
    app.include_router(feedback_router, prefix=settings.API_PREFIX)

    return app
