"""Where the artifacts of one document version live, and which reader starts on a file."""

from __future__ import annotations

from dataclasses import dataclass

from .models import Reader

IMAGE_EXTENSIONS = frozenset({"png", "jpg", "jpeg", "tif", "tiff", "webp"})


@dataclass(frozen=True)
class ArtifactPaths:
    """Keys of every artifact of one version. Keeping the derived ones allows a rebuild without re-reading."""

    raw: str
    parsed: str
    ocr: str
    canonical: str
    chunks: str
    embeddings: str

    @classmethod
    def for_version(cls, document_id: str, version: str, filename: str) -> ArtifactPaths:
        prefix = f"{document_id}/{version}"
        return cls(
            raw=f"{prefix}/{filename}",
            parsed=f"{prefix}/parsed.json",
            ocr=f"{prefix}/ocr.json",
            canonical=f"{prefix}/canonical.json",
            chunks=f"{prefix}/chunks.jsonl",
            embeddings=f"{prefix}/embeddings.jsonl",
        )


def reader_for(filename: str) -> Reader:
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    return Reader.OCR if extension in IMAGE_EXTENSIONS else Reader.PARSER
