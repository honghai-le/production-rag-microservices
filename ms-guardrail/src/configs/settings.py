from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration settings."""

    model_config = SettingsConfigDict(extra="ignore")

    APP_NAME: str = Field(default="ms-guardrail", description="Human-readable application name.")
    ENVIRONMENT: Literal["development", "qa", "staging", "production"] = Field(
        default="development",
        description="Application environment. gRPC reflection is off in production.",
    )
    LOG_LEVEL: str = Field(default="INFO", description="Application log level.")
    AWS_REGION: str = Field(default="us-east-1", description="Region of Bedrock and Secrets Manager.")

    GRPC_PORT: int = Field(default=50051, description="Port the gRPC server listens on.")
    GRPC_MAX_CONCURRENT_RPCS: int = Field(default=200, description="Calls handled at once; more wait.")
    GRPC_MAX_MESSAGE_BYTES: int = Field(default=4 * 1024 * 1024, description="Largest request or response.")
    GRPC_SHUTDOWN_GRACE_SECONDS: float = Field(
        default=20.0,
        description="Time given to calls in flight after SIGTERM. Keep it under the ECS stop timeout (30 s).",
    )

    GUARDRAIL_ID: str = Field(description="Bedrock guardrail identifier.")
    GUARDRAIL_VERSION: str = Field(default="DRAFT", description="Bedrock guardrail version.")
    MAX_TEXT_CHARS: int = Field(default=20_000, description="Longest text accepted by CheckInput and CheckOutput.")

    PII_ENTITIES: list[str] = Field(
        default=["PERSON", "EMAIL_ADDRESS", "PHONE_NUMBER", "CREDIT_CARD", "IBAN_CODE"],
        description="Presidio entity types to mask (JSON list in the environment).",
    )
    PII_LANGUAGE: str = Field(default="en", description="Presidio and spaCy language.")
    PII_SCORE_THRESHOLD: float = Field(default=0.5, description="Minimum Presidio score.")

    VAULT_MONGO_URI_SECRET_ID: str = Field(description="Secrets Manager ID of the DocumentDB connection string.")
    VAULT_DATABASE: str = Field(default="guardrail", description="DocumentDB database of the token vault.")
    VAULT_TTL_SECONDS: int = Field(default=7200, description="How long token values are kept.")


@lru_cache()
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


settings = get_settings()
