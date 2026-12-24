"""Classify chat text and attachments for the future ingestion pipeline."""

from dataclasses import dataclass
from enum import StrEnum
from pathlib import PurePath


class InputKind(StrEnum):
    """Input categories handled by the chat composer."""

    TEXT = "text"
    DOCUMENT = "document"
    IMAGE = "image"
    OTHER = "other"


DOCUMENT_EXTENSIONS = frozenset({".pdf", ".txt"})
IMAGE_EXTENSIONS = frozenset(
    {".bmp", ".gif", ".jpeg", ".jpg", ".png", ".tif", ".tiff", ".webp"}
)


@dataclass(frozen=True, slots=True)
class ClassifiedInput:
    """Normalized input descriptor ready for a future ingestion service."""

    kind: InputKind
    text: str | None = None
    file_name: str | None = None
    file_path: str | None = None
    extension: str | None = None


def classify_text(text: str) -> ClassifiedInput | None:
    """Return a text input descriptor, or ``None`` for blank input."""
    normalized_text = text.strip()
    if not normalized_text:
        return None
    return ClassifiedInput(kind=InputKind.TEXT, text=normalized_text)


def classify_file(
    file_name: str,
    *,
    file_path: str | None = None,
) -> ClassifiedInput:
    """Classify an attachment by its file extension."""
    extension = PurePath(file_name).suffix.lower()
    if extension in DOCUMENT_EXTENSIONS:
        kind = InputKind.DOCUMENT
    elif extension in IMAGE_EXTENSIONS:
        kind = InputKind.IMAGE
    else:
        kind = InputKind.OTHER

    return ClassifiedInput(
        kind=kind,
        file_name=PurePath(file_name).name,
        file_path=file_path,
        extension=extension or None,
    )
