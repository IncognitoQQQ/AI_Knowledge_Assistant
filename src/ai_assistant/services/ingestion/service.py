"""Coordinate document loading, hashing, chunking, and embeddings in memory."""

from __future__ import annotations

import asyncio
from pathlib import Path

from ai_assistant.services.ingestion.document_hasher import sha256_bytes
from ai_assistant.services.ingestion.document_loader import DocumentLoader
from ai_assistant.services.ingestion.embeddings import EmbeddingProvider
from ai_assistant.services.ingestion.models import (
    DocumentIngestionResult,
    DocumentInput,
    IngestionError,
    IngestionStatus,
)
from ai_assistant.services.ingestion.semantic_chunker import SemanticChunker
from ai_assistant.services.observability import (
    ObservabilityService,
    get_observability_service,
)
from ai_assistant.services.vector_store import PostgresVectorStore


class IngestionService:
    """Process a batch of PDF/TXT files without writing document data to disk."""

    def __init__(
        self,
        document_loader: DocumentLoader,
        semantic_chunker: SemanticChunker,
        embedding_provider: EmbeddingProvider,
        vector_store: PostgresVectorStore | None = None,
        *,
        observability: ObservabilityService | None = None,
    ) -> None:
        self._document_loader = document_loader
        self._semantic_chunker = semantic_chunker
        self._embedding_provider = embedding_provider
        self._vector_store = vector_store
        self._observability = observability or get_observability_service()

    async def ingest_files(
        self, documents: tuple[DocumentInput, ...]
    ) -> tuple[DocumentIngestionResult, ...]:
        with self._observability.span(
            "ingestion.batch", attributes={"document_count": len(documents)}
        ) as batch_span:
            results = await self._ingest_documents(documents)
            batch_span.set_output(
                status="complete" if all(r.status != IngestionStatus.FAILED for r in results) else "partial",
                completed_count=sum(r.status == IngestionStatus.COMPLETE for r in results),
                duplicate_count=sum(r.status == IngestionStatus.DUPLICATE for r in results),
                failed_count=sum(r.status == IngestionStatus.FAILED for r in results),
                chunk_count=sum(len(r.chunks) for r in results),
            )
            return results

    async def _ingest_documents(
        self, documents: tuple[DocumentInput, ...]
    ) -> tuple[DocumentIngestionResult, ...]:
        results: list[DocumentIngestionResult] = []
        first_result_by_hash: dict[str, DocumentIngestionResult] = {}

        for document in documents:
            try:
                with self._observability.span(
                    "ingestion.document",
                    attributes={"file_type": Path(document.file_name).suffix.lower()},
                ) as document_span:
                    result = await self._ingest_document(
                        document, first_result_by_hash
                    )
                    results.append(result)
                    document_span.set_output(
                        status=result.status.value,
                        chunk_count=len(result.chunks),
                        embedding_count=len(result.embeddings),
                    )
            except Exception as error:
                results.append(
                    DocumentIngestionResult(
                        file_name=document.file_name,
                        status=IngestionStatus.FAILED,
                        file_path=document.file_path,
                        error=IngestionError(message=str(error), stage="ingestion"),
                    )
                )

        return tuple(results)

    async def _ingest_document(
        self,
        document: DocumentInput,
        first_result_by_hash: dict[str, DocumentIngestionResult],
    ) -> DocumentIngestionResult:
        file_path = Path(document.file_path)
        if not file_path.is_file():
            raise FileNotFoundError("Файл недоступний за вказаним шляхом.")
        content = await asyncio.to_thread(file_path.read_bytes)
        content_hash = await asyncio.to_thread(sha256_bytes, content)
        if self._vector_store is not None:
            indexed_file_name = await self._vector_store.find_document(content_hash)
            if indexed_file_name is not None:
                return DocumentIngestionResult(
                    file_name=document.file_name,
                    status=IngestionStatus.DUPLICATE,
                    file_path=document.file_path,
                    sha256=content_hash,
                    duplicate_of=indexed_file_name,
                )
        original_result = first_result_by_hash.get(content_hash)
        if original_result is not None:
            return DocumentIngestionResult(
                file_name=document.file_name,
                status=IngestionStatus.DUPLICATE,
                file_path=document.file_path,
                sha256=content_hash,
                duplicate_of=original_result.file_name,
            )

        sections = await asyncio.to_thread(self._document_loader.load, document, content)
        chunks = await asyncio.to_thread(
            self._semantic_chunker.chunk,
            sections,
        )
        if not chunks:
            raise ValueError("Не вдалося створити текстові фрагменти.")
        chunk_embeddings = await self._embedding_provider.embed_texts(
            tuple(chunk.text for chunk in chunks)
        )
        if len(chunk_embeddings) != len(chunks):
            raise RuntimeError("Embedding provider повернув неповну відповідь.")
        if self._vector_store is not None:
            await self._vector_store.store_document(
                document_hash=content_hash,
                file_name=document.file_name,
                file_path=document.file_path,
                chunks=chunks,
                embeddings=chunk_embeddings,
            )

        result = DocumentIngestionResult(
            file_name=document.file_name,
            status=IngestionStatus.COMPLETE,
            file_path=document.file_path,
            sha256=content_hash,
            chunks=chunks,
            embeddings=chunk_embeddings,
        )
        first_result_by_hash[content_hash] = result
        return result

    async def close(self) -> None:
        """Release provider resources after the in-memory batch completes."""
        close_provider = getattr(self._embedding_provider, "close", None)
        try:
            if close_provider is not None:
                await close_provider()
        finally:
            if self._vector_store is not None:
                await self._vector_store.close()
