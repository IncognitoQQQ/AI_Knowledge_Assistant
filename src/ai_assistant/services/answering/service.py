"""Embed a question, retrieve evidence, and generate a grounded answer."""

from __future__ import annotations

from ai_assistant.services.answering.generation import AnswerGenerator
from ai_assistant.services.answering.models import AssistantAnswer
from ai_assistant.services.ingestion.embeddings import EmbeddingProvider
from ai_assistant.services.retrieval import RetrievalConfig, RetrievalService
from ai_assistant.services.retrieval.service import VectorSearch
from ai_assistant.services.observability import (
    ObservabilityService,
    get_observability_service,
)


class KnowledgeQueryService:
    """Coordinate semantic retrieval and answer generation for one question."""

    def __init__(
        self,
        embedding_provider: EmbeddingProvider,
        vector_store: VectorSearch,
        answer_generator: AnswerGenerator,
        *,
        result_limit: int = 5,
        candidate_limit: int | None = None,
        minimum_similarity: float | None = None,
        observability: ObservabilityService | None = None,
    ) -> None:
        self._embedding_provider = embedding_provider
        self._vector_store = vector_store
        self._answer_generator = answer_generator
        self._observability = observability or get_observability_service()
        self._result_limit = result_limit
        retrieval_config = RetrievalConfig(
            candidate_limit=result_limit if candidate_limit is None else candidate_limit,
            result_limit=result_limit,
            minimum_similarity=minimum_similarity,
        )
        self._retrieval_service = RetrievalService(
            embedding_provider,
            vector_store,
            config=retrieval_config,
            observability=self._observability,
        )

    async def answer(self, question: str) -> AssistantAnswer:
        """Return a source-grounded response to a non-empty user question."""
        normalized_question = question.strip()
        with self._observability.span("knowledge_query.answer", attributes={
            "result_limit": self._result_limit,
        }) as answer_span:
            matches = await self._retrieval_service.retrieve(normalized_question)
            answer = await self._answer_generator.generate(normalized_question, matches)
            answer_span.set_output(
                status="complete",
                source_count=len(answer.sources),
                answer_character_count=len(answer.text),
            )
            return answer

    async def close(self) -> None:
        """Release API and database connections used by this question."""
        try:
            await self._embedding_provider.close()
        finally:
            try:
                await self._answer_generator.close()
            finally:
                await self._vector_store.close()
