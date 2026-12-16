from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable

from fastapi import Request, Response

from src.infrastructures.context import request_id_var

RequestHandler = Callable[[Request], Awaitable[Response]]

REQUEST_ID_HEADER = "X-Request-ID"


async def request_id_middleware(request: Request, call_next: RequestHandler) -> Response:
    request_id = request.headers.get(REQUEST_ID_HEADER) or str(uuid.uuid4())
    request.state.request_id = request_id
    request_id_var.set(request_id)  # the gRPC clients send it on as x-request-id
    response = await call_next(request)
    response.headers[REQUEST_ID_HEADER] = request_id
    return response
