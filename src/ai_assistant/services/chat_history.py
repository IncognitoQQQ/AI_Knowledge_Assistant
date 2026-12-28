"""Persist local conversations and search their text without a model call."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from ai_assistant.components.chat_messages import ChatMessage
from ai_assistant.services.answering.models import SourceCitation


@dataclass(frozen=True, slots=True)
class ChatSummary:
    """Small history-list projection for one stored conversation."""

    conversation_id: str
    title: str
    updated_at: str
    message_count: int
    preview: str


class ChatHistoryStore:
    """Store conversations in a local SQLite database and search text locally."""

    def __init__(self, database_path: Path | None = None) -> None:
        self._database_path = database_path or self._default_database_path()
        self._lock = threading.RLock()
        self._initialize()

    @staticmethod
    def _default_database_path() -> Path:
        if os.name == "nt":
            base_directory = Path(os.getenv("LOCALAPPDATA", Path.home()))
            return base_directory / "AI Knowledge Assistant" / "chat-history.sqlite3"
        base_directory = Path(
            os.getenv("XDG_DATA_HOME", Path.home() / ".local" / "share")
        )
        return base_directory / "ai-knowledge-assistant" / "chat-history.sqlite3"

    def _connect(self) -> sqlite3.Connection:
        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self._database_path, timeout=5)
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize(self) -> None:
        with self._lock, self._connect() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS chats (
                    conversation_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                )"""
            )
            connection.execute(
                """CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id TEXT NOT NULL REFERENCES chats(conversation_id)
                        ON DELETE CASCADE,
                    position INTEGER NOT NULL,
                    role TEXT NOT NULL,
                    text TEXT NOT NULL,
                    sources_json TEXT NOT NULL,
                    UNIQUE(conversation_id, position)
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS chat_messages_conversation_idx "
                "ON chat_messages(conversation_id, position)"
            )

    def save_messages(
        self,
        conversation_id: str | None,
        messages: list[ChatMessage],
    ) -> str | None:
        """Save the current transcript and return its stable conversation ID."""
        if not messages:
            return conversation_id

        stable_id = conversation_id or str(uuid.uuid4())
        first_user_message = next(
            (message.text.strip() for message in messages if message.role == "user"),
            "Розмова",
        )
        title = " ".join(first_user_message.split())[:100] or "Розмова"
        now = datetime.now(timezone.utc).isoformat()
        serialized_messages = [
            (
                position,
                message.role,
                message.text,
                json.dumps(
                    [
                        {
                            "number": source.number,
                            "file_name": source.file_name,
                            "page_numbers": list(source.page_numbers),
                            "chunk_index": source.chunk_index,
                        }
                        for source in message.sources
                    ],
                    ensure_ascii=False,
                ),
            )
            for position, message in enumerate(messages)
        ]

        with self._lock, self._connect() as connection:
            connection.execute(
                "INSERT INTO chats (conversation_id, title, created_at, updated_at) "
                "VALUES (?, ?, ?, ?) ON CONFLICT(conversation_id) DO UPDATE SET "
                "updated_at = excluded.updated_at",
                (stable_id, title, now, now),
            )
            connection.execute(
                "DELETE FROM chat_messages WHERE conversation_id = ?", (stable_id,)
            )
            connection.executemany(
                "INSERT INTO chat_messages "
                "(conversation_id, position, role, text, sources_json) "
                "VALUES (?, ?, ?, ?, ?)",
                [
                    (stable_id, position, role, text, sources_json)
                    for position, role, text, sources_json in serialized_messages
                ],
            )
        return stable_id

    def list_chats(self, search_text: str = "") -> tuple[ChatSummary, ...]:
        """Return chats newest-first, matching a plain local substring search."""
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                """SELECT c.conversation_id, c.title, c.updated_at,
                          COUNT(m.id),
                          (SELECT latest.text FROM chat_messages AS latest
                           WHERE latest.conversation_id = c.conversation_id
                           ORDER BY latest.position DESC LIMIT 1)
                   FROM chats AS c
                   LEFT JOIN chat_messages AS m
                     ON m.conversation_id = c.conversation_id
                   GROUP BY c.conversation_id
                   ORDER BY c.updated_at DESC"""
            ).fetchall()
            query = search_text.strip().casefold()
            matching_ids: set[str] | None = None
            if query:
                matching_ids = set()
                for conversation_id, text in connection.execute(
                    "SELECT conversation_id, text FROM chat_messages"
                ):
                    if query in str(text).casefold():
                        matching_ids.add(str(conversation_id))

        summaries = []
        for conversation_id, title, updated_at, message_count, preview in rows:
            title_text = str(title)
            if query and query not in title_text.casefold():
                if matching_ids is None or str(conversation_id) not in matching_ids:
                    continue
            summaries.append(
                ChatSummary(
                    conversation_id=str(conversation_id),
                    title=title_text,
                    updated_at=str(updated_at),
                    message_count=int(message_count),
                    preview=str(preview or ""),
                )
            )
        return tuple(summaries)

    def load_messages(self, conversation_id: str) -> list[ChatMessage]:
        """Load a full transcript, including document citations, from disk."""
        with self._lock, self._connect() as connection:
            rows = connection.execute(
                "SELECT role, text, sources_json FROM chat_messages "
                "WHERE conversation_id = ? ORDER BY position",
                (conversation_id,),
            ).fetchall()
        messages: list[ChatMessage] = []
        for role, text, sources_json in rows:
            sources = tuple(
                SourceCitation(
                    number=int(source["number"]),
                    file_name=str(source["file_name"]),
                    page_numbers=tuple(int(page) for page in source["page_numbers"]),
                    chunk_index=int(source["chunk_index"]),
                )
                for source in json.loads(sources_json)
            )
            messages.append(
                ChatMessage(role=role, text=str(text), sources=sources)
            )
        return messages

    def delete_chat(self, conversation_id: str) -> None:
        """Permanently remove one conversation and all its stored messages."""
        with self._lock, self._connect() as connection:
            connection.execute(
                "DELETE FROM chats WHERE conversation_id = ?", (conversation_id,)
            )
