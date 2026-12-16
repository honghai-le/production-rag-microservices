"""File kind from the first bytes and the extension.

OOXML (docx, xlsx) and zip share a signature, and OLE2 (doc, xls) share another,
so the extension decides between them; the signature catches renamed files.
"""

from __future__ import annotations

from .models import FileKind

ZIP = b"PK\x03\x04"
OLE2 = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1"


def detect_kind(head: bytes, filename: str) -> FileKind | None:
    """None when no parser handles the file."""
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if head.startswith(b"%PDF"):
        return FileKind.PDF
    if head.startswith(ZIP) and extension in ("docx", "xlsx"):
        return FileKind(extension)
    if head.startswith(OLE2) and extension in ("doc", "xls"):
        return FileKind(extension)
    if extension == "csv":
        return FileKind.CSV
    if extension in ("txt", "md"):
        return FileKind.TEXT
    return None
