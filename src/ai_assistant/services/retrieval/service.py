"""Embed user queries and retrieve ranked document evidence."""

from __future__ import annotations

from typing import Protocol

from ai_assistant.services.retrieval.models import RetrievalConfig
from ai_assistant.services.retrieval.reranking import ChunkReranker, SimilarityReranker
from ai_assistant.services.vector_store import VectorMatch


class TextEmbedder(Protocol):
    """Create one vector for each query text in input order."""

    async def embed_texts(
        self, texts: tuple[str, ...]
    ) -> tuple[tuple[float, ...], ...]: ...


class VectorSearch(Protocol):
    """Minimal vector-store contract required by retrieval."""

    async def search_similar(
        self, query_embedding: tuple[float, ...], *, limit: int = 5
    ) -> tuple[VectorMatch, ...]: ...


class RetrievalService:
    """Turn a natural-language query into ranked, filtered evidence chunks."""

    def __init__(
        self,
        embedding_provider: TextEmbedder,
        vector_store: VectorSearch,
        *,
        config: RetrievalConfig | None = None,
        reranker: ChunkReranker | None = None,
    ) -> None:
        self._embedding_provider = embedding_provider
        self._vector_store = vector_store
        self._config = config or RetrievalConfig()
        self._reranker = reranker or SimilarityReranker()

    async def retrieve(self, question: str) -> tuple[VectorMatch, ...]:
        """Return the most relevant evidence for a non-empty question."""
        normalized_question = question.strip()
        if not normalized_question:
            raise ValueError("Введіть запитання.")

        query_embeddings = await self._embedding_provider.embed_texts(
            (normalized_question,)
        )
        if len(query_embeddings) != 1:
            raise RuntimeError("Не вдалося створити embedding для запитання.")

        candidates = await self._vector_store.search_similar(
            query_embeddings[0], limit=self._config.candidate_limit
        )
        return self._reranker.rerank(
            normalized_question,
            candidates,
            limit=self._config.result_limit,
            minimum_similarity=self._config.minimum_similarity,
        )
