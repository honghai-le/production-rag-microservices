"""Status changes shared by the use cases: the lifecycle check, then a conditional write."""

from __future__ import annotations

from src.applications.errors import InvalidStatusChangeError, NotFoundError
from src.applications.ports import DocumentStorePort
from src.domains import DocumentStatus, DocumentVersion, can_transition


def ensure_transition(current: DocumentVersion, target: DocumentStatus) -> None:
    if not can_transition(current.status, target):
        raise InvalidStatusChangeError(
            f"A version in {current.status} cannot become {target}.",
            detail={"document_id": current.document_id, "version": current.version},
        )


def change_status(
    store: DocumentStorePort,
    document_id: str,
    version: str,
    target: DocumentStatus,
    *,
    reason: str | None = None,
) -> None:
    current = store.get_version(document_id, version)
    if current.status is target:
        return  # a retried step: already done
    ensure_transition(current, target)
    store.set_status(document_id, version, expected=current.status, target=target, reason=reason)


def visible_version(store: DocumentStorePort, document_id: str, version: str, *, tenant: str) -> DocumentVersion:
    """A version of another tenant is reported as missing, so its existence does not leak."""
    found = store.get_version(document_id, version)
    if found.metadata.tenant != tenant:
        raise NotFoundError("Document version not found.", detail={"document_id": document_id, "version": version})
    return found
