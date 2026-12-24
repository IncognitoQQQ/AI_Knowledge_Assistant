"""Embed a question, retrieve evidence, and generate a grounded answer."""

from __future__ import annotations

from ai_assistant.services.answering.generation import AnswerGenerator
from ai_assistant.services.answering.models import AssistantAnswer
from ai_assistant.services.ingestion.embeddings import EmbeddingProvider
from ai_assistant.services.vector_store import PostgresVectorStore


class KnowledgeQueryService:
    """Coordinate semantic retrieval and answer generation for one question."""

    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        vector_store: PostgresVectorStore,
        answer_generator: AnswerGenerator,
        *,
        result_limit: int = 5,
    ) -> None:
        if result_limit < 1:
            raise ValueError("Ліміт результатів має бути більшим за нуль.")
        self._embedding_provider = embedding_provider
        self._vector_store = vector_store
        self._answer_generator = answer_generator
        self._result_limit = result_limit

    async def answer(self, question: str) -> AssistantAnswer:
        """Return a source-grounded response to a non-empty user question."""
        normalized_question = question.strip()
        if not normalized_question:
            raise ValueError("Введіть запитання.")

        query_embeddings = await self._embedding_provider.embed_texts(
            (normalized_question,)
        )
        if len(query_embeddings) != 1:
            raise RuntimeError("Не вдалося створити embedding для запитання.")

        matches = await self._vector_store.search_similar(
            query_embeddings[0], limit=self._result_limit
        )
        return await self._answer_generator.generate(normalized_question, matches)

    async def close(self) -> None:
        """Release API and database connections used by this question."""
        try:
            await self._embedding_provider.close()
        finally:
            try:
                await self._answer_generator.close()
            finally:
                await self._vector_store.close()
