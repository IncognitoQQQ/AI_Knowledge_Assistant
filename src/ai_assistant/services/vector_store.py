"""Postgres/pgvector persistence for ingested document chunks."""

from __future__ import annotations

import asyncio
import math
from dataclasses import dataclass

from psycopg import AsyncConnection
from psycopg.rows import dict_row

from ai_assistant.services.ingestion.models import TextChunk


EMBEDDING_DIMENSIONS = 1536


@dataclass(frozen=True, slots=True)
class VectorMatch:
    """A chunk returned by cosine similarity search."""

    document_hash: str
    file_name: str
    file_path: str
    chunk_index: int
    text: str
    page_numbers: tuple[int, ...]
    similarity: float


class PostgresVectorStore:
    """Persist document metadata and chunk vectors in the local PostgreSQL."""

    def __init__(self, database_url: str) -> None:
        if not database_url.strip():
            raise ValueError("Не отримано адресу локальної бази PostgreSQL.")
        self._database_url = database_url
        self._connection: AsyncConnection | None = None

    async def _get_connection(self) -> AsyncConnection:
        if self._connection is None or self._connection.closed:
            self._connection = await AsyncConnection.connect(
                self._database_url, row_factory=dict_row, autocommit=True
            )
            await self._initialize_schema()
        return self._connection

    async def _initialize_schema(self) -> None:
        """Enable pgvector and create document tables and cosine HNSW index."""
        assert self._connection is not None
        async with self._connection.transaction():
            await self._connection.execute("CREATE EXTENSION IF NOT EXISTS vector")
            await self._connection.execute(
                """CREATE TABLE IF NOT EXISTS documents (
                       sha256 CHAR(64) PRIMARY KEY,
                       file_name TEXT NOT NULL,
                       file_path TEXT NOT NULL,
                       indexed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                   )"""
            )
            await self._connection.execute(
                f"""CREATE TABLE IF NOT EXISTS document_chunks (
                       id BIGSERIAL PRIMARY KEY,
                       document_sha256 CHAR(64) NOT NULL REFERENCES documents(sha256)
                           ON DELETE CASCADE,
                       chunk_index INTEGER NOT NULL,
                       text TEXT NOT NULL,
                       page_numbers INTEGER[] NOT NULL DEFAULT '{{}}',
                       embedding VECTOR({EMBEDDING_DIMENSIONS}) NOT NULL,
                       UNIQUE (document_sha256, chunk_index)
                   )"""
            )
            await self._connection.execute(
                """CREATE INDEX IF NOT EXISTS document_chunks_embedding_hnsw
                   ON document_chunks USING hnsw (embedding vector_cosine_ops)"""
            )

    async def find_document(self, document_hash: str) -> str | None:
        """Return the indexed file name for a content hash, if present."""
        connection = await self._get_connection()
        cursor = await connection.execute(
            "SELECT file_name FROM documents WHERE sha256 = %s", (document_hash,)
        )
        row = await cursor.fetchone()
        return row["file_name"] if row else None

    async def store_document(
        self,
        *,
        document_hash: str,
        file_name: str,
        file_path: str,
        chunks: tuple[TextChunk, ...],
        embeddings: tuple[tuple[float, ...], ...],
    ) -> None:
        """Atomically replace one document and all of its chunk embeddings."""
        if len(chunks) != len(embeddings):
            raise ValueError("Кількість embeddings не відповідає кількості фрагментів.")
        if not chunks:
            raise ValueError("Не можна зберегти документ без фрагментів.")
        for embedding in embeddings:
            _validate_embedding(embedding)

        connection = await self._get_connection()
        async with connection.transaction():
            await connection.execute(
                """INSERT INTO documents (sha256, file_name, file_path)
                   VALUES (%s, %s, %s)
                   ON CONFLICT (sha256) DO UPDATE SET
                       file_name = EXCLUDED.file_name,
                       file_path = EXCLUDED.file_path,
                       indexed_at = NOW()""",
                (document_hash, file_name, file_path),
            )
            await connection.execute(
                "DELETE FROM document_chunks WHERE document_sha256 = %s",
                (document_hash,),
            )
            async with connection.cursor() as cursor:
                await cursor.executemany(
                    """INSERT INTO document_chunks
                       (document_sha256, chunk_index, text, page_numbers, embedding)
                       VALUES (%s, %s, %s, %s, %s::vector)""",
                    [
                        (
                            document_hash,
                            chunk.chunk_index,
                            chunk.text,
                            list(chunk.page_numbers),
                            _format_vector(embedding),
                        )
                        for chunk, embedding in zip(chunks, embeddings, strict=True)
                    ],
                )

    async def search_similar(
        self, query_embedding: tuple[float, ...], *, limit: int = 5
    ) -> tuple[VectorMatch, ...]:
        """Return the nearest chunks by cosine similarity."""
        _validate_embedding(query_embedding)
        if limit < 1:
            raise ValueError("Ліміт результатів має бути більшим за нуль.")

        connection = await self._get_connection()
        cursor = await connection.execute(
            """SELECT d.sha256 AS document_hash, d.file_name, d.file_path,
                      c.chunk_index, c.text, c.page_numbers,
                      1 - (c.embedding <=> %s::vector) AS similarity
               FROM document_chunks AS c
               JOIN documents AS d ON d.sha256 = c.document_sha256
               ORDER BY c.embedding <=> %s::vector
               LIMIT %s""",
            (_format_vector(query_embedding), _format_vector(query_embedding), limit),
        )
        rows = await cursor.fetchall()
        return tuple(
            VectorMatch(
                document_hash=row["document_hash"].strip(),
                file_name=row["file_name"],
                file_path=row["file_path"],
                chunk_index=row["chunk_index"],
                text=row["text"],
                page_numbers=tuple(row["page_numbers"]),
                similarity=float(row["similarity"]),
            )
            for row in rows
        )

    async def close(self) -> None:
        """Release the database connection after an ingestion batch."""
        if self._connection is not None and not self._connection.closed:
            await self._connection.close()


def _validate_embedding(embedding: tuple[float, ...]) -> None:
    if len(embedding) != EMBEDDING_DIMENSIONS:
        raise ValueError(
            f"Очікується embedding з {EMBEDDING_DIMENSIONS} вимірами, "
            f"отримано {len(embedding)}."
        )
    if not all(math.isfinite(value) for value in embedding):
        raise ValueError("Embedding містить нечислові або нескінченні значення.")


def _format_vector(values: tuple[float, ...]) -> str:
    return "[" + ",".join(format(value, ".9g") for value in values) + "]"
