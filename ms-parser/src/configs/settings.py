from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration settings."""

    model_config = SettingsConfigDict(extra="ignore")

    APP_NAME: str = Field(default="ms-parser", description="Human-readable application name.")
    ENVIRONMENT: Literal["development", "qa", "staging", "production"] = Field(
        default="development", description="Application environment."
    )
    LOG_LEVEL: str = Field(default="INFO", description="Application log level.")
    AWS_REGION: str = Field(default="us-east-1", description="Region of the S3 buckets.")

    MIN_CHARS_PER_PAGE: int = Field(default=50, description="Fewer characters plus an image: a scan, sent to OCR.")
    MAX_BAD_CHAR_RATIO: float = Field(default=0.1, description="More replacement characters: broken font, OCR.")
    MAX_IMAGE_AREA_RATIO: float = Field(default=0.8, description="Page mostly covered by an image: OCR.")
    MAX_FILE_MB: int = Field(default=100, description="Larger files fail with FileTooLargeError.")
    MAX_SHEET_ROWS: int = Field(default=100_000, description="Rows read per sheet.")
    SOFFICE_PATH: str = Field(default="/opt/libreoffice/program/soffice", description="LibreOffice, for .doc.")
    SOFFICE_TIMEOUT_SECONDS: int = Field(default=120, description="Time allowed for one .doc conversion.")


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
