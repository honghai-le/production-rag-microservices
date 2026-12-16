from __future__ import annotations

from fastapi import Depends

from src.applications.use_cases import CreateUploadUseCase
from src.configs.settings import Settings
from src.presenters.apis.dependencies.common import get_settings
from src.presenters.clients import get_document_store, get_object_storage


def get_create_upload_use_case(settings: Settings = Depends(get_settings)) -> CreateUploadUseCase:
    return CreateUploadUseCase(
        get_object_storage(),
        get_document_store(),
        landing_bucket=settings.LANDING_BUCKET,
        max_bytes=settings.MAX_UPLOAD_MB * 1024 * 1024,
        url_ttl=settings.UPLOAD_URL_TTL_SECONDS,
    )
