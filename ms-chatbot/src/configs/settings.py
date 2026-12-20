from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration settings."""

    model_config = SettingsConfigDict(extra="ignore")

    APP_NAME: str = Field(default="ms-chatbot", description="Human-readable application name.")
    ENVIRONMENT: Literal["development", "qa", "staging", "production"] = Field(
        default="development",
        description="Application environment (development, qa, staging, production).",
    )
    ROOT_PATH: str = Field(default="", description="ASGI root path when mounted behind a reverse proxy.")
    API_PREFIX: str = Field(default="/api/v1", description="Prefix applied to versioned API routes.")
    LOG_LEVEL: str = Field(default="INFO", description="Application log level.")
    CORS_ALLOWED_ORIGINS: list[str] = Field(
        default=[],
        description="Origins of the web app (JSON list). Credentials are allowed, so never use ['*'].",
    )
    SSE_PING_SECONDS: int = Field(default=15, description="Keep-alive comment interval on SSE streams.")
    AWS_REGION: str = Field(default="us-east-1", description="Region of Bedrock, EventBridge and Secrets Manager.")

    # How a message becomes queries and decisions.
    PLANNER_MODE: Literal["split", "orchestrator"] = Field(
        default="split",
        description=(
            "split: ms-query-translator, then ms-routing (with speculative search in between). "
            "orchestrator: one ms-orchestrator call that returns both."
        ),
    )

    # Internal services over gRPC (ECS Service Connect names).
    GUARDRAIL_TARGET: str = Field(default="guardrail:50051", description="ms-guardrail gRPC address.")
    QUERY_TRANSLATOR_TARGET: str = Field(default="query-translator:50051", description="ms-query-translator.")
    ROUTING_TARGET: str = Field(default="routing:50051", description="ms-routing gRPC address.")
    RETRIEVER_TARGET: str = Field(default="retriever:50051", description="ms-retriever gRPC address.")
    VALIDATOR_TARGET: str = Field(default="validator:50051", description="ms-validator gRPC address.")
    ORCHESTRATOR_TARGET: str = Field(
        default="orchestrator:50051", description="ms-orchestrator gRPC address (PLANNER_MODE=orchestrator)."
    )
    GRPC_TIMEOUT_SECONDS: float = Field(default=5.0, description="Deadline of one internal gRPC call.")
    ROUTING_TIMEOUT_SECONDS: float = Field(
        default=12.0,
        description="Deadline of ms-routing Route. Above its reasoning timeout, so a slow model degrades there.",
    )
    ORCHESTRATOR_TIMEOUT_SECONDS: float = Field(
        default=30.0,
        description=(
            "Deadline of ms-orchestrator PlanTurn. Above its own deadline (AGENT_DEADLINE_SECONDS, 25 s with the "
            "agent strategy), so a slow plan degrades there."
        ),
    )
    RETRIEVE_TIMEOUT_SECONDS: float = Field(
        default=10.0, description="Deadline of ms-retriever Retrieve (embed, search and rerank)."
    )
    CHECK_ANSWER_TIMEOUT_SECONDS: float = Field(
        default=30.0, description="Deadline of ms-validator CheckAnswer, which calls a judge model."
    )
    GRPC_MAX_MESSAGE_BYTES: int = Field(default=4 * 1024 * 1024, description="Largest gRPC message.")

    # Retrieval (ms-retriever does the search; these are this service's asks)
    RETRIEVE_TOP_N: int = Field(default=8, description="Passages given to the answer model for one query.")
    SPECULATIVE_SEARCH: bool = Field(
        default=True,
        description="Split mode: search knowledge questions while ms-routing decides; discarded unless SEARCH.",
    )

    # Handoff
    CASE_EVENT_BUS: str = Field(description="EventBridge bus that receives HandoffRequested events.")
    DEFAULT_HANDOFF_QUEUE: str = Field(
        default="general", description="Queue of a handoff the routing policy did not set (routing unavailable)."
    )

    # Generation
    ANSWER_MODEL_ID: str = Field(default="anthropic.claude-opus-5-5", description="Claude model on Bedrock.")
    ANSWER_EFFORT: Literal["low", "medium", "high", "xhigh", "max"] = Field(
        default="medium", description="Claude effort level."
    )
    ANSWER_MAX_TOKENS: int = Field(default=4096, description="Output token limit of one answer.")
    ANSWER_TIMEOUT_SECONDS: float = Field(default=60.0, description="Timeout of one answer stream.")
    MAX_RETRIES: int = Field(default=2, description="SDK retries on throttling and 5xx.")
    HISTORY_TURNS: int = Field(default=6, description="Recent turns used to understand a follow-up.")

    # State
    MONGO_URI_SECRET_ID: str = Field(description="Secrets Manager ID of the DocumentDB connection string.")
    MONGO_DATABASE: str = Field(default="chatbot", description="DocumentDB database.")
    ANSWER_CACHE_TTL_SECONDS: int = Field(default=86400, description="How long verified answers are reused.")

    # Auth (OIDC access tokens from the identity provider)
    JWT_ISSUER: str = Field(description="Expected iss claim.")
    JWT_AUDIENCE: str = Field(description="Expected aud claim.")
    JWT_JWKS_URL: str = Field(description="Where the signing keys are published.")


@lru_cache()
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


settings = get_settings()
