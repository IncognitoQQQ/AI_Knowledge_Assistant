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
    """Return candidates in descending vector similarity, applying a score floor."""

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
        return tuple(ranked_candidates[:limit])
