from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from pymongo import AsyncMongoClient

from src.applications.use_cases import CheckInputUseCase, CheckOutputUseCase, ScanContentUseCase, UnmaskUseCase
from src.configs.settings import Settings
from src.infrastructures.aws import read_secret_field
from src.infrastructures.guardrails import BedrockGuardrailsPolicy
from src.infrastructures.pii import PresidioMasker
from src.infrastructures.vaults import DocumentDbTokenVault


@dataclass
class ServerState:
    """Singletons built once at startup; the gRPC counterpart of FastAPI's app.state."""

    settings: Settings
    mongo_client: AsyncMongoClient[dict[str, Any]]
    content_policy: BedrockGuardrailsPolicy
    pii_masker: PresidioMasker
    token_vault: DocumentDbTokenVault


async def build_state(settings: Settings) -> ServerState:
    mongo_uri = await read_secret_field(settings.VAULT_MONGO_URI_SECRET_ID, "uri", region=settings.AWS_REGION)
    # DocumentDB: TLS on, and no retryable writes (not supported).
    mongo_client: AsyncMongoClient[dict[str, Any]] = AsyncMongoClient(mongo_uri, tls=True, retryWrites=False)
    token_vault = DocumentDbTokenVault(
        mongo_client, database=settings.VAULT_DATABASE, ttl_seconds=settings.VAULT_TTL_SECONDS
    )
    await token_vault.ensure_indexes()
    return ServerState(
        settings=settings,
        mongo_client=mongo_client,
        content_policy=BedrockGuardrailsPolicy(
            region=settings.AWS_REGION,
            guardrail_id=settings.GUARDRAIL_ID,
            guardrail_version=settings.GUARDRAIL_VERSION,
        ),
        pii_masker=PresidioMasker(
            entities=settings.PII_ENTITIES,
            language=settings.PII_LANGUAGE,
            score_threshold=settings.PII_SCORE_THRESHOLD,
        ),
        token_vault=token_vault,
    )


async def close_state(state: ServerState) -> None:
    await state.mongo_client.close()


def get_check_input_use_case(state: ServerState) -> CheckInputUseCase:
    return CheckInputUseCase(
        content_policy=state.content_policy,
        pii_masker=state.pii_masker,
        token_vault=state.token_vault,
        max_chars=state.settings.MAX_TEXT_CHARS,
    )


def get_check_output_use_case(state: ServerState) -> CheckOutputUseCase:
    return CheckOutputUseCase(
        content_policy=state.content_policy,
        pii_masker=state.pii_masker,
        max_chars=state.settings.MAX_TEXT_CHARS,
    )


def get_unmask_use_case(state: ServerState) -> UnmaskUseCase:
    return UnmaskUseCase(token_vault=state.token_vault)


def get_scan_content_use_case(state: ServerState) -> ScanContentUseCase:
    return ScanContentUseCase(
        content_policy=state.content_policy,
        pii_masker=state.pii_masker,
        max_chars=state.settings.MAX_TEXT_CHARS,
    )
