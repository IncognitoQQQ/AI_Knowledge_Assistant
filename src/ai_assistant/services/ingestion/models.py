"""Data contracts passed between ingestion pipeline stages."""

from dataclasses import dataclass
from enum import StrEnum


@dataclass(frozen=True, slots=True)
class DocumentInput:
    file_name: str
    file_path: str


@dataclass(frozen=True, slots=True)
class TextChunk:
    text: str
    chunk_index: int
    page_numbers: tuple[int, ...] = ()


class IngestionStatus(StrEnum):
    COMPLETE = "complete"
    FAILED = "failed"
    DUPLICATE = "duplicate"


@dataclass(frozen=True, slots=True)
class IngestionError:
    message: str
    stage: str


@dataclass(frozen=True, slots=True)
class DocumentIngestionResult:
    file_name: str
    status: IngestionStatus
    file_path: str | None = None
    sha256: str | None = None
    chunks: tuple[TextChunk, ...] = ()
    embeddings: tuple[tuple[float, ...], ...] = ()
    error: IngestionError | None = None
    duplicate_of: str | None = None
