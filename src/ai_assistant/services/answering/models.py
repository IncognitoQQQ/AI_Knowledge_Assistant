"""Results and citations returned by document-grounded question answering."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SourceCitation:
    """A retrieved document fragment shown as evidence for an answer."""

    number: int
    file_name: str
    page_numbers: tuple[int, ...]
    chunk_index: int


@dataclass(frozen=True, slots=True)
class AssistantAnswer:
    """Generated response and the source fragments supplied to the model."""

    text: str
    sources: tuple[SourceCitation, ...] = ()
