from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration settings."""

    model_config = SettingsConfigDict(extra="ignore")

    APP_NAME: str = Field(default="ms-embedder", description="Human-readable application name.")
    ENVIRONMENT: Literal["development", "qa", "staging", "production"] = Field(
        default="development", description="Application environment."
    )
    LOG_LEVEL: str = Field(default="INFO", description="Application log level.")
    AWS_REGION: str = Field(default="us-east-1", description="Region of Bedrock, S3 and DynamoDB.")

    EMBED_MODEL_ID: str = Field(default="cohere.embed-v4:0", description="Cohere Embed 4 on Bedrock.")
    EMBED_DIMENSION: int = Field(
        default=1024, description="Vector size. Must match the knowledge index mapping; changing it means a re-index."
    )
    BATCH_SIZE: int = Field(default=48, description="Texts sent in one Bedrock call.")
    MAX_RETRIES: int = Field(default=5, description="botocore retries (adaptive mode) on throttling.")
    MAX_QUERY_TEXTS: int = Field(default=8, description="Most texts in one search_query request (chat path).")
    CACHE_TABLE: str = Field(default="", description="DynamoDB table of the chunk embedding cache; empty turns it off.")
    CACHE_TTL_DAYS: int = Field(default=90, description="Days a cached vector is kept.")


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
