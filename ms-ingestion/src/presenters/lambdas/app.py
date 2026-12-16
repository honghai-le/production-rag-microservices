from __future__ import annotations

import logging
from dataclasses import dataclass

from src.configs.settings import get_settings
from src.presenters.lambdas.exception_handling import LambdaHandler, log_errors
from src.presenters.lambdas.handlers import (
    handle_check_content,
    handle_index_chunks,
    handle_mark_failed,
    handle_mark_staging,
    handle_normalize,
    handle_register_version,
    handle_scan_result,
)


@dataclass(frozen=True)
class LambdaHandlers:
    scan_result: LambdaHandler
    register_version: LambdaHandler
    normalize: LambdaHandler
    check_content: LambdaHandler
    index_chunks: LambdaHandler
    mark_staging: LambdaHandler
    mark_failed: LambdaHandler


def create_handlers() -> LambdaHandlers:
    settings = get_settings()
    # The Lambda runtime installs its own log handler; only the level is set here.
    logging.getLogger().setLevel(settings.LOG_LEVEL.upper())
    return LambdaHandlers(
        scan_result=log_errors(handle_scan_result),
        register_version=log_errors(handle_register_version),
        normalize=log_errors(handle_normalize),
        check_content=log_errors(handle_check_content),
        index_chunks=log_errors(handle_index_chunks),
        mark_staging=log_errors(handle_mark_staging),
        mark_failed=log_errors(handle_mark_failed),
    )
