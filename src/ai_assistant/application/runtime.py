"""Coordinate database and ingestion service lifecycles."""

from __future__ import annotations

import asyncio
import sys

from ai_assistant.services.answering.factory import create_knowledge_query_service
from ai_assistant.services.answering.models import AssistantAnswer
from ai_assistant.services.ingestion import DocumentIngestionResult, DocumentInput
from ai_assistant.services.ingestion.factory import create_ingestion_service
from ai_assistant.services.local_database import LocalPostgresRuntime
from ai_assistant.services.chat_history import ChatHistoryStore
from ai_assistant.services.observability import (
    configure_opik,
    configure_structured_logging,
)
from ai_assistant.services.settings import (
    CredentialStore,
    SettingsStore,
    create_credential_store,
)


class ApplicationRuntime:
    """Own infrastructure services used during one desktop app session."""

    def __init__(self) -> None:
        configure_structured_logging()
        self.settings_store = SettingsStore()
        self.chat_history_store = ChatHistoryStore()
        self.credential_store: CredentialStore = create_credential_store()
        observer_settings = self.settings_store.load().observer
        if observer_settings.enabled:
            configure_opik(
                enabled=True,
                api_key=self.credential_store.read("opik_api_key"),
                url_override=observer_settings.url_override,
                workspace=observer_settings.workspace,
                project_name=observer_settings.project_name,
            )
        else:
            configure_structured_logging()
        self._database = LocalPostgresRuntime()
        self._database_url: str | None = None
        self._startup_task: asyncio.Task[str] | None = None
        self._active_operations = 0
        self._operations_idle = asyncio.Event()
        self._operations_idle.set()
        self._is_shutting_down = False

    def start_database(self) -> asyncio.Task[str]:
        """Start PostgreSQL in a worker thread without blocking the UI."""
        if self._startup_task is None:
            self._startup_task = asyncio.create_task(
                asyncio.to_thread(self._database.start)
            )
        return self._startup_task

    async def wait_for_database(self) -> str:
        """Wait for startup and return the database connection URL."""
        self._database_url = await self.start_database()
        return self._database_url

    async def ingest(
        self, documents: tuple[DocumentInput, ...]
    ) -> tuple[DocumentIngestionResult, ...]:
        """Index a batch while keeping shutdown synchronized with ingestion."""
        if self._is_shutting_down:
            raise RuntimeError("Застосунок завершує роботу.")
        if self._database_url is None:
            raise RuntimeError("Локальна база PostgreSQL ще не запущена.")
        self._active_operations += 1
        self._operations_idle.clear()
        ingestion_service = None
        try:
            database_url = await asyncio.to_thread(self._database.ensure_running)
            self._database_url = database_url
            ingestion_service = create_ingestion_service(
                self.settings_store,
                self.credential_store,
                database_url=database_url,
            )
            return await ingestion_service.ingest_files(documents)
        finally:
            try:
                if ingestion_service is not None:
                    await ingestion_service.close()
            finally:
                self._active_operations -= 1
                if self._active_operations == 0:
                    self._operations_idle.set()

    async def answer(self, question: str) -> AssistantAnswer:
        """Retrieve document context and generate a cited answer."""
        if self._is_shutting_down:
            raise RuntimeError("Застосунок завершує роботу.")
        if self._database_url is None:
            raise RuntimeError("Локальна база PostgreSQL ще не запущена.")

        api_key = self.credential_store.read("openai_api_key")
        if not api_key:
            raise RuntimeError("Додайте OpenAI API key у налаштуваннях.")

        self._active_operations += 1
        self._operations_idle.clear()
        query_service = None
        try:
            database_url = await asyncio.to_thread(self._database.ensure_running)
            self._database_url = database_url
            query_service = create_knowledge_query_service(
                api_key,
                database_url,
            )
            return await query_service.answer(question)
        finally:
            try:
                if query_service is not None:
                    await query_service.close()
            finally:
                self._active_operations -= 1
                if self._active_operations == 0:
                    self._operations_idle.set()

    async def stop(self) -> None:
        """Wait for active work and stop the local database cleanly."""
        if self._is_shutting_down:
            return
        self._is_shutting_down = True
        await self._operations_idle.wait()
        if self._startup_task is not None:
            try:
                await self._startup_task
            except Exception:
                pass
        try:
            await asyncio.to_thread(self._database.stop)
        except Exception as error:
            print(f"[vector-store] shutdown_error={error}", file=sys.stderr, flush=True)
