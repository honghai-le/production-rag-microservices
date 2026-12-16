from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration settings."""

    model_config = SettingsConfigDict(extra="ignore")

    APP_NAME: str = Field(default="ms-chunking", description="Human-readable application name.")
    ENVIRONMENT: Literal["development", "qa", "staging", "production"] = Field(
        default="development", description="Application environment."
    )
    LOG_LEVEL: str = Field(default="INFO", description="Application log level.")
    AWS_REGION: str = Field(default="us-east-1", description="Region of the S3 buckets.")

    TARGET_TOKENS: int = Field(default=512, description="Size a text chunk is packed up to.")
    OVERLAP_TOKENS: int = Field(default=64, description="Text repeated from the end of the previous chunk.")
    MIN_TOKENS: int = Field(default=40, description="A smaller last piece is merged into the one before.")
    PARENT_CHILD: bool = Field(default=False, description="Also write one parent chunk per section.")
    PARENT_MAX_TOKENS: int = Field(default=2048, description="Size limit of a parent chunk.")
    STRATEGY_VERSION: str = Field(
        default="chunking-2026-12-16.1",
        description="Written on every chunk. Change it with any rule change, so re-chunked documents can be found.",
    )


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
