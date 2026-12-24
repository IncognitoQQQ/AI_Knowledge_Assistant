"""Integration tests for the embedded PostgreSQL vector store."""

from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path

from ai_assistant.services.ingestion.models import TextChunk
from ai_assistant.services.local_database import LocalPostgresRuntime
from ai_assistant.services.vector_store import PostgresVectorStore


class PostgresVectorStoreIntegrationTests(unittest.IsolatedAsyncioTestCase):
    loop_factory = asyncio.SelectorEventLoop

    async def asyncSetUp(self) -> None:
        self._temporary_directory = tempfile.TemporaryDirectory()
        database_path = Path(self._temporary_directory.name, "postgres-data")
        self._database_runtime = LocalPostgresRuntime(database_path)
        self._database_url = await asyncio.to_thread(self._database_runtime.start)
        self._vector_store = PostgresVectorStore(self._database_url)

    async def asyncTearDown(self) -> None:
        await self._vector_store.close()
        await asyncio.to_thread(self._database_runtime.stop)
        self._temporary_directory.cleanup()

    async def test_document_chunks_can_be_stored_and_retrieved_by_similarity(self) -> None:
        expected_embedding = (1.0,) + (0.0,) * 1535
        await self._vector_store.store_document(
            document_hash="b" * 64,
            file_name="return-policy.txt",
            file_path="C:/documents/return-policy.txt",
            chunks=(
                TextChunk(
                    text="Повернення товару доступне протягом 30 днів.",
                    chunk_index=0,
                    page_numbers=(1,),
                ),
            ),
            embeddings=(expected_embedding,),
        )

        matches = await self._vector_store.search_similar(expected_embedding, limit=3)

        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0].file_name, "return-policy.txt")
        self.assertEqual(matches[0].text, "Повернення товару доступне протягом 30 днів.")
        self.assertEqual(matches[0].page_numbers, (1,))
        self.assertAlmostEqual(matches[0].similarity, 1.0)


if __name__ == "__main__":
    unittest.main()
