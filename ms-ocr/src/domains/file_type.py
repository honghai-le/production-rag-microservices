"""File type from the first bytes, not the extension."""

from __future__ import annotations

_SIGNATURES = {
    b"%PDF": "application/pdf",
    b"\x89PNG": "image/png",
    b"\xff\xd8\xff": "image/jpeg",
    b"II*\x00": "image/tiff",
    b"MM\x00*": "image/tiff",
}


def detect_media_type(head: bytes) -> str | None:
    """None when the file is not a PDF, PNG, JPEG or TIFF."""
    for signature, media_type in _SIGNATURES.items():
        if head.startswith(signature):
            return media_type
    return None
