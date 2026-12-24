"""Manage the bundled PostgreSQL server and its persistent local data folder."""

from __future__ import annotations

import os
import threading
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any

def default_postgres_data_path() -> Path:
    """Return the per-user directory for the durable PostgreSQL cluster."""
    if os.name == "nt":
        base_directory = Path(
            os.environ.get("LOCALAPPDATA", os.environ.get("APPDATA", Path.home()))
        )
        return base_directory / "AI Knowledge Assistant" / "postgres-data"

    base_directory = Path(
        os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")
    )
    return base_directory / "ai-knowledge-assistant" / "postgres-data"


class LocalPostgresRuntime:
    """Start and stop the bundled PostgreSQL process while preserving its data."""

    def __init__(self, data_path: Path | None = None) -> None:
        self._data_path = data_path or default_postgres_data_path()
        self._context: AbstractContextManager[Any] | None = None
        self._database_url: str | None = None
        self._lock = threading.RLock()

    def start(self) -> str:
        """Initialize the cluster if needed, start PostgreSQL, and return its URI."""
        import embedded_postgres

        with self._lock:
            if self._context is None:
                self._data_path.mkdir(parents=True, exist_ok=True)
                context = embedded_postgres.get_server(str(self._data_path))
                server = context.__enter__()
                self._context = context
                self._database_url = server.get_uri()
            assert self._database_url is not None
            return self._database_url

    def stop(self) -> None:
        """Gracefully stop PostgreSQL without deleting its on-disk cluster."""
        with self._lock:
            if self._context is not None:
                context = self._context
                self._context = None
                self._database_url = None
                context.__exit__(None, None, None)
