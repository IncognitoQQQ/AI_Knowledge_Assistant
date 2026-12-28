"""Replaceable reranking strategies for vector search candidates."""

from __future__ import annotations

from typing import Protocol

from ai_assistant.services.vector_store import VectorMatch


class ChunkReranker(Protocol):
    """Order and filter vector search candidates for downstream generation."""

    def rerank(
        self,
        question: str,
        candidates: tuple[VectorMatch, ...],
        *,
        limit: int,
        minimum_similarity: float | None = None,
    ) -> tuple[VectorMatch, ...]: ...


class SimilarityReranker:
    """Rank by similarity while keeping one document from dominating evidence."""

    def __init__(self, max_per_document: int = 2) -> None:
        if max_per_document < 1:
            raise ValueError("Ліміт фрагментів на документ має бути більшим за нуль.")
        self._max_per_document = max_per_document

    def rerank(
        self,
        question: str,
        candidates: tuple[VectorMatch, ...],
        *,
        limit: int,
        minimum_similarity: float | None = None,
    ) -> tuple[VectorMatch, ...]:
        del question  # Reserved by the interface for lexical or model rerankers.
        relevant_candidates = (
            candidate
            for candidate in candidates
            if minimum_similarity is None
            or candidate.similarity >= minimum_similarity
        )
        ranked_candidates = sorted(
            relevant_candidates,
            key=lambda candidate: candidate.similarity,
            reverse=True,
        )
        selected: list[VectorMatch] = []
        counts_by_document: dict[str, int] = {}
        selected_chunks: set[tuple[str, int]] = set()
        for candidate in ranked_candidates:
            document_count = counts_by_document.get(candidate.document_hash, 0)
            if document_count >= self._max_per_document:
                continue
            selected.append(candidate)
            selected_chunks.add((candidate.document_hash, candidate.chunk_index))
            counts_by_document[candidate.document_hash] = document_count + 1
            if len(selected) == limit:
                break

        # Keep the per-document preference when multiple documents are present,
        # but do not return fewer results when the candidate pool contains only
        # one or two documents. The previous cap silently discarded useful
        # passages from a single long PDF.
        if len(selected) < limit:
            for candidate in ranked_candidates:
                chunk_key = (candidate.document_hash, candidate.chunk_index)
                if chunk_key in selected_chunks:
                    continue
                selected.append(candidate)
                selected_chunks.add(chunk_key)
                if len(selected) == limit:
                    break
        return tuple(selected)
