"""Build the configured question answering pipeline."""

from ai_assistant.services.answering.generation import OpenAIAnswerGenerator
from ai_assistant.services.answering.service import KnowledgeQueryService
from ai_assistant.services.ingestion.embeddings import OpenAIEmbeddingProvider
from ai_assistant.services.vector_store import PostgresVectorStore


def create_knowledge_query_service(
    api_key: str,
    database_url: str,
) -> KnowledgeQueryService:
    """Create embedding, vector search, and answer generation providers."""
    if not database_url.strip():
        raise ValueError("Локальна база PostgreSQL ще не запущена.")
    return KnowledgeQueryService(
        embedding_provider=OpenAIEmbeddingProvider(api_key),
        vector_store=PostgresVectorStore(database_url),
        answer_generator=OpenAIAnswerGenerator(api_key),
        candidate_limit=20,
        result_limit=5,
    )
