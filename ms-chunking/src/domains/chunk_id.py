"""Content-hash chunk ids: unchanged content keeps its id across document versions."""

from __future__ import annotations

import hashlib

from .models import ContentType


def chunk_id(document_id: str, content_type: ContentType, text: str) -> str:
    # The document version is left out on purpose: the same text in v2 is the same chunk as in v1.
    digest = hashlib.sha256(f"{document_id}\x1f{content_type.value}\x1f{text}".encode()).hexdigest()
    return f"ch_{digest[:32]}"
