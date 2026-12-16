from __future__ import annotations

from fastapi import Request

from src.configs.settings import Settings, get_settings as load_settings


def get_settings() -> Settings:
    return load_settings()


def get_request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "")
