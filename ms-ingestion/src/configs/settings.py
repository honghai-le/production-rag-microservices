from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration settings. One package, several Lambda functions: each reads what it needs."""

    model_config = SettingsConfigDict(extra="ignore")

    APP_NAME: str = Field(default="ms-ingestion", description="Human-readable application name.")
    ENVIRONMENT: Literal["development", "qa", "staging", "production"] = Field(
        default="development", description="Application environment."
    )
    ROOT_PATH: str = Field(default="", description="ASGI root path when mounted behind a reverse proxy.")
    API_PREFIX: str = Field(default="/api/v1", description="Prefix applied to versioned API routes.")
    LOG_LEVEL: str = Field(default="INFO", description="Application log level.")
    AWS_REGION: str = Field(default="us-east-1", description="Region of every AWS service used.")

    # Files
    LANDING_BUCKET: str = Field(description="Uploads land here and are scanned for malware.")
    QUARANTINE_BUCKET: str = Field(description="Files the malware scan did not clear.")
    RAW_BUCKET: str = Field(description="Clean originals, one key per document version.")
    DERIVED_BUCKET: str = Field(description="Parser, OCR, canonical, chunk and vector artifacts.")
    UPLOAD_URL_TTL_SECONDS: int = Field(default=900, description="Lifetime of a presigned upload.")
    MAX_UPLOAD_MB: int = Field(default=100, description="Largest file; the presigned POST policy enforces it.")

    # Workflow and events
    STATE_MACHINE_ARN: str = Field(default="", description="Ingestion state machine (the scan-result function).")
    EVENT_BUS_NAME: str = Field(default="default", description="Bus of the document.* events.")

    # Document state
    MONGO_URI_SECRET_ID: str = Field(description="Secrets Manager ID of the DocumentDB connection string.")
    MONGO_DATABASE: str = Field(default="ingestion", description="DocumentDB database.")

    # Knowledge index
    OPENSEARCH_HOST: str = Field(default="", description="OpenSearch domain endpoint, without https://.")
    OPENSEARCH_WRITE_ALIAS: str = Field(default="knowledge-write", description="Alias ingestion writes through.")

    # ms-guardrail over gRPC. Lambda cannot resolve ECS Service Connect names, so the call goes through the
    # internal load balancer: an HTTPS listener and a target group with protocol version gRPC.
    GUARDRAIL_TARGET: str = Field(default="", description="host:443 of the internal load balancer.")
    GUARDRAIL_TIMEOUT_SECONDS: float = Field(default=60.0, description="Deadline of one ScanContent call.")
    GRPC_MAX_MESSAGE_BYTES: int = Field(default=8 * 1024 * 1024, description="Largest gRPC message.")
    SCAN_PIECE_CHARS: int = Field(default=200_000, description="Document text is scanned in pieces this size.")

    # Access. API Gateway's JWT authorizer verifies the token; these name the claims the API reads.
    TENANT_CLAIM: str = Field(default="tenant", description="Claim holding the caller's tenant.")
    ROLES_CLAIM: str = Field(default="roles", description="Claim holding the caller's roles.")
    UPLOADER_ROLE: str = Field(default="knowledge-uploader", description="May upload documents.")
    REVIEWER_ROLE: str = Field(default="knowledge-reviewer", description="May approve, reject and delete.")


@lru_cache()
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]


settings = get_settings()
