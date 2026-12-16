from __future__ import annotations

import logging

from fastapi import FastAPI

from src.configs.settings import get_settings
from src.presenters.apis.exception_handlers import register_exception_handlers
from src.presenters.apis.middlewares import request_id_middleware
from src.presenters.apis.routes import documents_router, health_router, uploads_router


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig()  # no-op on Lambda, whose runtime installs its own handler
    logging.getLogger().setLevel(settings.LOG_LEVEL.upper())

    # No lifespan: clients are built on first use (src/presenters/clients.py), see api_handler.py.
    app = FastAPI(title=settings.APP_NAME, root_path=settings.ROOT_PATH)

    # No CORS middleware: API Gateway answers CORS preflight requests itself, before the JWT authorizer.
    app.middleware("http")(request_id_middleware)

    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(uploads_router, prefix=settings.API_PREFIX)
    app.include_router(documents_router, prefix=settings.API_PREFIX)

    return app
