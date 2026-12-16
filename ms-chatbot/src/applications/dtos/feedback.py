from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from src.domains import UserContext


@dataclass(frozen=True)
class SubmitFeedbackRequest:
    interaction_id: str
    user: UserContext
    rating: Literal["up", "down"]
    comment: str | None = None
