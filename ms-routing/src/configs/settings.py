from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration settings."""

    model_config = SettingsConfigDict(extra="ignore")

    APP_NAME: str = Field(default="ms-routing", description="Human-readable application name.")
    ENVIRONMENT: Literal["development", "qa", "staging", "production"] = Field(
        default="development",
        description="Application environment. gRPC reflection is off in production.",
    )
    LOG_LEVEL: str = Field(default="INFO", description="Application log level.")
    AWS_REGION: str = Field(default="us-east-1", description="Region of AppConfig.")

    GRPC_PORT: int = Field(default=50051, description="Port the gRPC server listens on.")
    GRPC_MAX_CONCURRENT_RPCS: int = Field(default=200, description="Calls handled at once; more wait.")
    GRPC_MAX_MESSAGE_BYTES: int = Field(default=4 * 1024 * 1024, description="Largest request or response.")
    GRPC_SHUTDOWN_GRACE_SECONDS: float = Field(
        default=20.0,
        description="Time given to calls in flight after SIGTERM. Keep it under the ECS stop timeout (30 s).",
    )

    POLICY_SOURCE: Literal["file", "appconfig"] = Field(
        default="file",
        description="Where the routing policy comes from: the bundled YAML file or AWS AppConfig.",
    )
    POLICY_FILE: str = Field(default="policy/policy.yaml", description="Policy file when POLICY_SOURCE=file.")
    APPCONFIG_APPLICATION: str = Field(default="rag", description="AppConfig application.")
    APPCONFIG_ENVIRONMENT: str = Field(default="dev", description="AppConfig environment.")
    APPCONFIG_PROFILE: str = Field(default="routing-policy", description="AppConfig configuration profile.")
    POLICY_REFRESH_SECONDS: int = Field(default=60, description="How often the policy is reloaded.")


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
