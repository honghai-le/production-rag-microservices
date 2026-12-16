from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration settings (gRPC server and evaluation CLI)."""

    model_config = SettingsConfigDict(extra="ignore")

    APP_NAME: str = Field(default="ms-validator", description="Human-readable application name.")
    ENVIRONMENT: Literal["development", "qa", "staging", "production"] = Field(
        default="development",
        description="Application environment. gRPC reflection is off in production.",
    )
    LOG_LEVEL: str = Field(default="INFO", description="Application log level.")
    AWS_REGION: str = Field(default="us-east-1", description="Region of Bedrock and SQS.")

    GRPC_PORT: int = Field(default=50051, description="Port the gRPC server listens on.")
    GRPC_MAX_CONCURRENT_RPCS: int = Field(default=200, description="Calls handled at once; more wait.")
    GRPC_MAX_MESSAGE_BYTES: int = Field(default=4 * 1024 * 1024, description="Largest request or response.")
    GRPC_SHUTDOWN_GRACE_SECONDS: float = Field(
        default=20.0,
        description="Time given to calls in flight after SIGTERM. Keep it under the ECS stop timeout (30 s).",
    )

    JUDGE_MODEL_ID: str = Field(default="anthropic.claude-opus-5-5", description="Claude judge model on Bedrock.")
    JUDGE_EFFORT: Literal["low", "medium", "high", "xhigh", "max"] = Field(
        default="medium", description="Claude effort level."
    )
    JUDGE_MAX_TOKENS: int = Field(default=4096, description="Output token limit per judge call.")
    JUDGE_TIMEOUT_SECONDS: float = Field(default=30.0, description="Timeout of one judge call.")
    MAX_RETRIES: int = Field(default=2, description="SDK retries on throttling and 5xx.")

    REVIEW_QUEUE_URL: str = Field(default="", description="SQS queue that collects answers for human review.")
    METRICS_NAMESPACE: str = Field(default="Rag/Quality", description="CloudWatch namespace of the metrics.")


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
