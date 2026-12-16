from __future__ import annotations

from fastapi import APIRouter, Depends

from src.configs.settings import Settings
from src.presenters.apis.dependencies import get_settings
from src.presenters.apis.models import HealthResponseBody

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponseBody)
def health(settings: Settings = Depends(get_settings)) -> HealthResponseBody:
    return HealthResponseBody(
        status="ok",
        app_name=settings.APP_NAME,
        environment=settings.ENVIRONMENT,
    )
