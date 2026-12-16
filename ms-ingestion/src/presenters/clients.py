"""Adapters shared by the API and the step functions.

Each is built on first use and kept for the life of the Lambda execution environment. A function builds
only what its code path touches, so Normalize, for example, never reads the DocumentDB secret.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from pymongo import MongoClient

from src.configs.settings import get_settings
from src.infrastructures.aws import read_secret_field
from src.infrastructures.events import EventBridgePublisher
from src.infrastructures.grpc_clients import GrpcGuardrailContentScanner
from src.infrastructures.search import OpenSearchIndexWriter, create_opensearch_client
from src.infrastructures.storages import S3ObjectStorage
from src.infrastructures.stores import DocumentDbDocumentStore
from src.infrastructures.workflows import StepFunctionsWorkflow


@lru_cache(maxsize=1)
def get_object_storage() -> S3ObjectStorage:
    return S3ObjectStorage(region=get_settings().AWS_REGION)


@lru_cache(maxsize=1)
def get_document_store() -> DocumentDbDocumentStore:
    settings = get_settings()
    uri = read_secret_field(settings.MONGO_URI_SECRET_ID, "uri", region=settings.AWS_REGION)
    # DocumentDB: TLS on, and no retryable writes (not supported).
    client: MongoClient[dict[str, Any]] = MongoClient(uri, tls=True, retryWrites=False)
    store = DocumentDbDocumentStore(client, database=settings.MONGO_DATABASE)
    store.ensure_indexes()
    return store


@lru_cache(maxsize=1)
def get_index_writer() -> OpenSearchIndexWriter:
    settings = get_settings()
    client = create_opensearch_client(settings.OPENSEARCH_HOST, region=settings.AWS_REGION)
    return OpenSearchIndexWriter(client, alias=settings.OPENSEARCH_WRITE_ALIAS)


@lru_cache(maxsize=1)
def get_content_scanner() -> GrpcGuardrailContentScanner:
    settings = get_settings()
    return GrpcGuardrailContentScanner(
        settings.GUARDRAIL_TARGET,
        timeout=settings.GUARDRAIL_TIMEOUT_SECONDS,
        max_message_bytes=settings.GRPC_MAX_MESSAGE_BYTES,
    )


@lru_cache(maxsize=1)
def get_event_publisher() -> EventBridgePublisher:
    settings = get_settings()
    return EventBridgePublisher(settings.EVENT_BUS_NAME, region=settings.AWS_REGION)


@lru_cache(maxsize=1)
def get_workflow() -> StepFunctionsWorkflow:
    settings = get_settings()
    return StepFunctionsWorkflow(settings.STATE_MACHINE_ARN, region=settings.AWS_REGION)
