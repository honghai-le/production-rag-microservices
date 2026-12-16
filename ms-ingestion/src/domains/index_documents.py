"""Knowledge-index documents, shaped by src/infrastructures/search/index_mapping.json (dynamic: strict)."""

from __future__ import annotations

from typing import Any


def index_document_id(chunk_id: str, version: str) -> str:
    # The version is part of the id: staging chunks of v2 sit beside the live chunks of v1 until approval.
    return f"{chunk_id}:{version}"


def index_document(chunk: dict[str, Any], vector: list[float]) -> dict[str, Any]:
    """One chunk with its vector, written with status staging."""
    # TODO: flatten chunk["metadata"] into top-level index fields; page = page_start;
    # valid_from defaults to now; status = "staging"; embedding = vector.
    raise NotImplementedError
