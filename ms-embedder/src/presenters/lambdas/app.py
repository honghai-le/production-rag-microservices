from __future__ import annotations

import logging

from src.configs.settings import get_settings
from src.presenters.lambdas.exception_handling import LambdaHandler, log_errors
from src.presenters.lambdas.handlers import handle_embed


def create_handler() -> LambdaHandler:
    settings = get_settings()
    # The Lambda runtime installs its own log handler; only the level is set here.
    logging.getLogger().setLevel(settings.LOG_LEVEL.upper())
    return log_errors(handle_embed)
