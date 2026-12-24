"""Replaceable embedding provider interface and OpenAI implementation."""

from __future__ import annotations

from typing import Protocol

from openai import AsyncOpenAI


class EmbeddingProvider(Protocol):
    """Create one embedding vector for each input text in order."""

    async def embed_texts(self, texts: tuple[str, ...]) -> tuple[tuple[float, ...], ...]: ...

    async def close(self) -> None: ...


class OpenAIEmbeddingProvider:
    """Generate document embeddings using OpenAI's text-embedding-3-small model."""

    MODEL_NAME = "text-embedding-3-small"

    def __init__(self, api_key: str) -> None:
        if not api_key.strip():
            raise ValueError("Додайте OpenAI API key у налаштуваннях.")
        self._client = AsyncOpenAI(api_key=api_key)

    async def embed_texts(self, texts: tuple[str, ...]) -> tuple[tuple[float, ...], ...]:
        if not texts:
            return ()
        embeddings: list[tuple[float, ...]] = []
        for batch_start in range(0, len(texts), 100):
            text_batch = texts[batch_start : batch_start + 100]
            response = await self._client.embeddings.create(
                model=self.MODEL_NAME,
                input=list(text_batch),
            )
            ordered_data = sorted(response.data, key=lambda item: item.index)
            embeddings.extend(
                tuple(float(value) for value in item.embedding) for item in ordered_data
            )
        return tuple(embeddings)

    async def close(self) -> None:
        await self._client.close()
