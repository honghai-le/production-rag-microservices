from __future__ import annotations

from typing import Any, Protocol


class EventPublisherPort(Protocol):
    def publish(self, detail_type: str, detail: dict[str, Any]) -> None:
        """document.staging, document.live, document.superseded, document.failed, document.deleted.

        Raise DependencyUnavailableError on failure.
        """
