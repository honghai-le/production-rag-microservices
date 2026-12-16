"""What is embedded for a chunk, and how inputs are grouped into model calls."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from typing import Any

from .models import EmbeddingInput


def embedding_text(chunk: dict[str, Any]) -> str:
    """Its context header, then its text: the header places a short chunk in its document."""
    return f"{chunk['context_header']}\n\n{chunk['text']}"


def batches(items: Sequence[EmbeddingInput], size: int) -> Iterator[list[EmbeddingInput]]:
    """Text-only items in batches of `size`; items with an image alone."""
    texts = [item for item in items if item.image_uri is None]
    for start in range(0, len(texts), size):
        yield texts[start : start + size]
    for item in items:
        if item.image_uri is not None:
            yield [item]
