from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration settings."""

    model_config = SettingsConfigDict(extra="ignore")

    APP_NAME: str = Field(default="ms-retriever", description="Human-readable application name.")
    ENVIRONMENT: Literal["development", "qa", "staging", "production"] = Field(
        default="development",
        description="Application environment. gRPC reflection is off in production.",
    )
    LOG_LEVEL: str = Field(default="INFO", description="Application log level.")
    AWS_REGION: str = Field(default="us-east-1", description="Region of Bedrock, Lambda and OpenSearch.")

    # gRPC presenter (ms-chatbot, over ECS Service Connect)
    GRPC_PORT: int = Field(default=50051, description="Port the gRPC server listens on.")
    GRPC_MAX_CONCURRENT_RPCS: int = Field(default=200, description="Calls handled at once; more wait.")
    GRPC_MAX_MESSAGE_BYTES: int = Field(default=4 * 1024 * 1024, description="Largest request or response.")
    GRPC_SHUTDOWN_GRACE_SECONDS: float = Field(
        default=20.0,
        description="Time given to calls in flight after SIGTERM. Keep it under the ECS stop timeout (30 s).",
    )

    # MCP presenter (other projects, over streamable HTTP behind a load balancer)
    MCP_PORT: int = Field(default=8080, description="Port of the MCP app (uvicorn --port).")
    MCP_RESOURCE_URL: str = Field(default="", description="Public URL of the MCP endpoint, e.g. https://host/mcp.")
    MCP_ISSUER_URL: str = Field(default="", description="OAuth authorization server that issues the tokens.")
    MCP_JWKS_URL: str = Field(default="", description="Where that server publishes its signing keys.")
    MCP_AUDIENCE: str = Field(default="", description="Expected aud claim of an MCP access token.")
    MCP_REQUIRED_SCOPES: list[str] = Field(default=["knowledge:read"], description="Scopes every call needs.")
    MCP_ALLOWED_HOSTS: list[str] = Field(
        default=[], description="Host headers accepted (JSON list), e.g. the load balancer's DNS name."
    )
    MCP_ALLOWED_ORIGINS: list[str] = Field(default=[], description="Origin headers accepted (JSON list).")

    # Retrieval
    EMBEDDER_FUNCTION_NAME: str = Field(description="ms-embedder Lambda, invoked with input_type search_query.")
    OPENSEARCH_HOST: str = Field(description="OpenSearch domain endpoint, without https://.")
    OPENSEARCH_INDEX_ALIAS: str = Field(default="knowledge-live", description="Alias of the live index.")
    INDEX_VERSION_CACHE_SECONDS: float = Field(default=60.0, description="How long the alias lookup is reused.")
    RERANK_MODEL_ID: str = Field(default="cohere.rerank-v3-5:0", description="Reranker on Bedrock.")
    MAX_QUERIES: int = Field(default=4, description="Queries per call; ms-routing's max_search_queries.")
    CANDIDATES_PER_QUERY: int = Field(default=40, description="Hits per search, and per query after fusion.")
    RERANK_TOP_N: int = Field(default=8, description="Passages returned when the caller sets no top_n.")
    MAX_TOP_N: int = Field(default=20, description="Most passages a caller may ask for.")
    MIN_RERANK_SCORE: float = Field(default=0.3, description="A query whose best passage is below is not covered.")
    MIN_PASSAGE_SCORE: float = Field(default=0.1, description="Passages below this are dropped.")

    # FAQ
    FAQ_SOURCE: Literal["file"] = Field(default="file", description="Only the bundled file for now; a database later.")
    FAQ_FILE: str = Field(default="config/faq.yaml", description="FAQ file when FAQ_SOURCE=file.")
    CONFIG_REFRESH_SECONDS: int = Field(default=60, description="How often the FAQ is reloaded.")


@lru_cache()
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


settings = get_settings()
