"""The canonical document (docs/contracts/canonical-document.schema.json): one shape, whoever read the file."""

from __future__ import annotations

from typing import Any


def merge_reader_outputs(parsed: dict[str, Any] | None, ocr: dict[str, Any] | None) -> dict[str, Any]:
    """Parser blocks in page order; OCR blocks replace the blocks of the pages OCR read."""
    # TODO: start from parsed (or from ocr alone for images); drop parsed blocks of OCR pages, insert the
    # OCR blocks there; renumber block ids; validate against canonical-document.schema.json.
    raise NotImplementedError


def document_text(document: dict[str, Any]) -> str:
    return "\n".join(block.get("text", "") for block in document["blocks"])


def text_pieces(text: str, max_chars: int) -> list[str]:
    """Pieces of at most max_chars, cut at line breaks where possible, so one gRPC message stays small."""
    # TODO: overlap pieces a little, so a phrase cut at a boundary is still seen whole once.
    pieces: list[str] = []
    current = ""
    for line in text.splitlines(keepends=True):
        if current and len(current) + len(line) > max_chars:
            pieces.append(current)
            current = ""
        current += line
        while len(current) > max_chars:  # one line longer than a piece
            pieces.append(current[:max_chars])
            current = current[max_chars:]
    if current:
        pieces.append(current)
    return pieces
