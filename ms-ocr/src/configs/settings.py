from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration settings."""

    model_config = SettingsConfigDict(extra="ignore")

    APP_NAME: str = Field(default="ms-ocr", description="Human-readable application name.")
    ENVIRONMENT: Literal["development", "qa", "staging", "production"] = Field(
        default="development", description="Application environment."
    )
    LOG_LEVEL: str = Field(default="INFO", description="Application log level.")
    AWS_REGION: str = Field(default="us-east-1", description="Region of S3, Bedrock and Textract.")

    OCR_MODEL_ID: str = Field(default="anthropic.claude-opus-5-5", description="Claude model on Bedrock.")
    OCR_EFFORT: Literal["low", "medium", "high"] = Field(default="medium", description="Claude effort level.")
    OCR_MAX_TOKENS: int = Field(default=8192, description="Output token limit for one page.")
    OCR_TIMEOUT_SECONDS: float = Field(default=120.0, description="Timeout of one Bedrock call.")
    MAX_RETRIES: int = Field(default=3, description="SDK retries on throttling and 5xx.")
    RENDER_DPI: int = Field(default=200, description="Resolution PDF pages are rendered at.")
    PAGE_CONCURRENCY: int = Field(default=4, description="Pages read at once. Mind the Bedrock quota.")
    OCR_FALLBACK: Literal["textract", "none"] = Field(
        default="textract", description="Reader for a page Claude fails on or declines."
    )
    MAX_PAGES: int = Field(default=200, description="Larger files fail with DocumentTooLargeError.")


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
