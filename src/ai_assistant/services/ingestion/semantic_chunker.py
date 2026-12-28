"""Create structure-aware chunks while preserving source page references."""

from __future__ import annotations

import math
import re

from ai_assistant.services.ingestion.document_loader import ExtractedSection
from ai_assistant.services.ingestion.models import TextChunk


class SemanticChunker:
    """Group headings and paragraphs up to a token budget without overlap."""

    def __init__(self, target_token_count: int = 800) -> None:
        self._target_token_count = target_token_count

    def chunk(self, sections: tuple[ExtractedSection, ...]) -> tuple[TextChunk, ...]:
        chunks: list[TextChunk] = []
        current_paragraphs: list[str] = []
        current_pages: set[int] = set()

        def append_chunk() -> None:
            if current_paragraphs:
                chunks.append(
                    TextChunk(
                        text="\n\n".join(current_paragraphs).strip(),
                        chunk_index=len(chunks),
                        page_numbers=tuple(sorted(current_pages)),
                    )
                )
                current_paragraphs.clear()
                current_pages.clear()

        for section in sections:
            paragraphs = [
                paragraph.strip()
                for paragraph in re.split(r"\n\s*\n", section.text)
                if paragraph.strip()
            ]
            for paragraph in paragraphs:
                for piece in self._split_long_paragraph(paragraph):
                    proposed_text = "\n\n".join([*current_paragraphs, piece])
                    if (
                        current_paragraphs
                        and self._count_tokens(proposed_text) > self._target_token_count
                    ):
                        append_chunk()
                    current_paragraphs.append(piece)
                    if section.page_number is not None:
                        current_pages.add(section.page_number)
        append_chunk()
        return tuple(chunks)

    def _split_long_paragraph(self, paragraph: str) -> list[str]:
        if self._count_tokens(paragraph) <= self._target_token_count:
            return [paragraph]

        sentences = re.split(r"(?<=[.!?。！？])\s+", paragraph)
        pieces: list[str] = []
        current_sentences: list[str] = []

        for sentence in sentences:
            proposed_text = " ".join([*current_sentences, sentence])
            if current_sentences and self._count_tokens(proposed_text) > self._target_token_count:
                pieces.append(" ".join(current_sentences))
                current_sentences = []
            if self._count_tokens(sentence) > self._target_token_count:
                if current_sentences:
                    pieces.append(" ".join(current_sentences))
                    current_sentences = []

                words = sentence.split()
                word_group: list[str] = []
                for word in words:
                    if self._count_tokens(word) > self._target_token_count:
                        if word_group:
                            pieces.append(" ".join(word_group))
                            word_group = []
                        pieces.extend(self._split_long_word(word))
                        continue
                    if (
                        word_group
                        and self._count_tokens(" ".join([*word_group, word]))
                        > self._target_token_count
                    ):
                        pieces.append(" ".join(word_group))
                        word_group = []
                    word_group.append(word)
                if word_group:
                    pieces.append(" ".join(word_group))
            else:
                current_sentences.append(sentence)
        if current_sentences:
            pieces.append(" ".join(current_sentences))
        return pieces

    def _count_tokens(self, text: str) -> int:
        """Estimate tokens locally without downloading a tokenizer vocabulary."""
        pieces = re.findall(r"\w+|[^\w\s]", text, flags=re.UNICODE)
        estimated_count = 0
        for piece in pieces:
            if piece.isascii() and piece.isalnum():
                estimated_count += max(1, math.ceil(len(piece) / 4))
            elif piece.isalnum():
                estimated_count += max(1, math.ceil(len(piece) / 3))
            else:
                estimated_count += 1
        return estimated_count

    def _split_long_word(self, word: str) -> list[str]:
        pieces: list[str] = []
        current_characters: list[str] = []
        for character in word:
            proposed_piece = "".join([*current_characters, character])
            if current_characters and self._count_tokens(proposed_piece) > self._target_token_count:
                pieces.append("".join(current_characters))
                current_characters = []
            current_characters.append(character)
        if current_characters:
            pieces.append("".join(current_characters))
        return pieces
