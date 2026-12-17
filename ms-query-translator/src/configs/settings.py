from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration settings."""

    model_config = SettingsConfigDict(extra="ignore")

    APP_NAME: str = Field(default="ms-query-translator", description="Human-readable application name.")
    ENVIRONMENT: Literal["development", "qa", "staging", "production"] = Field(
        default="development",
        description="Application environment. gRPC reflection is off in production.",
    )
    LOG_LEVEL: str = Field(default="INFO", description="Application log level.")
    AWS_REGION: str = Field(default="us-east-1", description="Region of Amazon Bedrock.")

    GRPC_PORT: int = Field(default=50051, description="Port the gRPC server listens on.")
    GRPC_MAX_CONCURRENT_RPCS: int = Field(default=200, description="Calls handled at once; more wait.")
    GRPC_MAX_MESSAGE_BYTES: int = Field(default=4 * 1024 * 1024, description="Largest request or response.")
    GRPC_SHUTDOWN_GRACE_SECONDS: float = Field(
        default=20.0,
        description="Time given to calls in flight after SIGTERM. Keep it under the ECS stop timeout (30 s).",
    )

    TRANSLATOR_MODEL_ID: str = Field(default="anthropic.claude-haiku-5-5", description="Claude model on Bedrock.")
    TRANSLATOR_EFFORT: Literal["low", "medium", "high"] = Field(default="low", description="Claude effort level.")
    TRANSLATOR_MAX_TOKENS: int = Field(default=2048, description="Output token limit per call.")
    MAX_QUERIES: int = Field(default=3, description="Most simple queries returned for one message.")
    HISTORY_TURNS: int = Field(default=6, description="Recent turns sent to the model.")
    REQUEST_TIMEOUT_SECONDS: float = Field(default=10.0, description="Timeout of one Bedrock call.")
    MAX_RETRIES: int = Field(default=2, description="SDK retries on throttling and 5xx.")

    SCOPE_SOURCE: Literal["file", "appconfig"] = Field(
        default="file",
        description="Where the assistant scope comes from: the bundled config/scope.yaml or AWS AppConfig.",
    )
    SCOPE_FILE: str = Field(default="config/scope.yaml", description="Scope file when SCOPE_SOURCE=file.")
    APPCONFIG_APPLICATION: str = Field(default="rag", description="AppConfig application.")
    APPCONFIG_ENVIRONMENT: str = Field(default="dev", description="AppConfig environment.")
    SCOPE_PROFILE: str = Field(default="assistant-scope", description="AppConfig profile of the scope.")
    FAQ_SOURCE: Literal["file"] = Field(
        default="file",
        description="Where the FAQ comes from. Only the bundled config/faq.yaml for now; a database later.",
    )
    FAQ_FILE: str = Field(default="config/faq.yaml", description="FAQ file when FAQ_SOURCE=file.")
    CONFIG_REFRESH_SECONDS: int = Field(default=60, description="How often the scope and the FAQ are reloaded.")


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
