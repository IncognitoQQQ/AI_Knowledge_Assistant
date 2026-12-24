"""Create the configured ingestion and vector-store pipeline for a batch."""

from ai_assistant.services.ingestion.document_loader import DocumentLoader
from ai_assistant.services.ingestion.embeddings import OpenAIEmbeddingProvider
from ai_assistant.services.ingestion.ocr import create_ocr_provider
from ai_assistant.services.ingestion.semantic_chunker import SemanticChunker
from ai_assistant.services.ingestion.service import IngestionService
from ai_assistant.services.settings import CredentialStore, SettingsStore
from ai_assistant.services.vector_store import PostgresVectorStore


def create_ingestion_service(
    settings_store: SettingsStore,
    credential_store: CredentialStore,
    *,
    database_url: str | None = None,
) -> IngestionService:
    """Build providers from persisted settings and the OS credential store."""
    settings = settings_store.load()
    api_key = credential_store.read("openai_api_key")
    if not api_key:
        raise RuntimeError("Додайте OpenAI API key у налаштуваннях.")
    if not database_url:
        raise RuntimeError("Локальна база PostgreSQL ще не запущена.")
    ocr_provider = create_ocr_provider(settings.ocr)
    document_loader = DocumentLoader(ocr_provider, settings.ocr)
    return IngestionService(
        document_loader=document_loader,
        semantic_chunker=SemanticChunker(target_token_count=800),
        embedding_provider=OpenAIEmbeddingProvider(api_key),
        vector_store=PostgresVectorStore(database_url),
    )
