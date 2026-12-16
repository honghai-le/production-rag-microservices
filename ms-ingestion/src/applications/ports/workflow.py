from __future__ import annotations

from typing import Any, Protocol


class WorkflowPort(Protocol):
    def start(self, name: str, payload: dict[str, Any]) -> str | None:
        """Execution ARN; None when an execution with this name already exists (a duplicate event).

        Raise DependencyUnavailableError on failure.
        """
