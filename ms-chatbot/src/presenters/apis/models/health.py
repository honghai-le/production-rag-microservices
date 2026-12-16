from __future__ import annotations

from pydantic import BaseModel


class HealthResponseBody(BaseModel):
    status: str
    app_name: str
    environment: str
