"""Manage the bundled PostgreSQL server and its persistent local data folder."""

from __future__ import annotations

import os
import subprocess
import threading
from contextlib import AbstractContextManager
from functools import wraps
from pathlib import Path
from typing import Any


POSTGRES_START_TIMEOUT_SECONDS = 90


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
        self._server: Any | None = None
        self._database_url: str | None = None
        self._lock = threading.RLock()

    def start(self) -> str:
        """Initialize the cluster if needed, start PostgreSQL, and return its URI."""
        import embedded_postgres
        import embedded_postgres._commands as postgres_commands
        import embedded_postgres.postgres_server as postgres_server

        with self._lock:
            if self._context is None:
                _disable_postgres_console_windows(postgres_commands, postgres_server)
                _allow_slow_postgres_start(postgres_server)
                self._data_path.mkdir(parents=True, exist_ok=True)
                context = embedded_postgres.get_server(str(self._data_path))
                server = context.__enter__()
                self._context = context
                self._server = server
                self._database_url = server.get_uri()
            assert self._database_url is not None
            return self._database_url

    def ensure_running(self) -> str:
        """Refresh the connection URI and restart PostgreSQL if it stopped."""
        with self._lock:
            if self._context is None or self._server is None:
                return self.start()

            # embedded-postgres caches the initial connection URI. Rechecking
            # here prevents operations from using a port left behind by a
            # server process that exited while the desktop app stayed open.
            self._server.ensure_postgres_running()
            self._database_url = self._server.get_uri()
            return self._database_url

    def stop(self) -> None:
        """Gracefully stop PostgreSQL without deleting its on-disk cluster."""
        with self._lock:
            if self._context is not None:
                context = self._context
                self._context = None
                self._server = None
                self._database_url = None
                context.__exit__(None, None, None)


def _allow_slow_postgres_start(postgres_server: Any) -> None:
    """Raise embedded-postgres' hard-coded 10 second pg_ctl process timeout.

    The dependency has no public timeout setting. Initializing or starting the
    bundled Windows cluster can take longer on a cold launch, especially while
    Windows Defender scans the extracted PostgreSQL binaries.
    """
    original_pg_ctl = postgres_server.pg_ctl
    if getattr(original_pg_ctl, "_knowledge_assistant_timeout", False):
        return

    @wraps(original_pg_ctl)
    def pg_ctl_with_start_timeout(args, *positional, **kwargs):
        if args and args[-1] == "start":
            kwargs["timeout"] = max(
                kwargs.get("timeout", 0), POSTGRES_START_TIMEOUT_SECONDS
            )
        return original_pg_ctl(args, *positional, **kwargs)

    pg_ctl_with_start_timeout._knowledge_assistant_timeout = True
    postgres_server.pg_ctl = pg_ctl_with_start_timeout


def _disable_postgres_console_windows(
    postgres_commands: Any, postgres_server: Any
) -> None:
    """Hide console windows created by bundled PostgreSQL commands on Windows."""
    if os.name != "nt":
        return

    for command_name in postgres_commands.__all__:
        command = getattr(postgres_commands, command_name)
        if getattr(command, "_knowledge_assistant_no_console", False):
            continue

        @wraps(command)
        def run_without_console(*args, _command=command, **kwargs):
            kwargs["creationflags"] = (
                kwargs.get("creationflags", 0) | subprocess.CREATE_NO_WINDOW
            )
            return _command(*args, **kwargs)

        run_without_console._knowledge_assistant_no_console = True
        setattr(postgres_commands, command_name, run_without_console)
        if hasattr(postgres_server, command_name):
            setattr(postgres_server, command_name, run_without_console)
