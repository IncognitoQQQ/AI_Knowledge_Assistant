"""Persist privacy-safe operation metrics for the Statistics screen."""

from __future__ import annotations

import json
import os
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class MetricsStore:
    """Keep bounded operational events in a small local SQLite database."""

    def __init__(self, database_path: Path | None = None) -> None:
        if database_path is None:
            if os.name == "nt":
                base = Path(os.getenv("LOCALAPPDATA", Path.home()))
                database_path = base / "AI Knowledge Assistant" / "metrics.sqlite3"
            else:
                base = Path(os.getenv("XDG_DATA_HOME", Path.home() / ".local/share"))
                database_path = base / "ai-knowledge-assistant" / "metrics.sqlite3"
        self._database_path = database_path
        self._lock = threading.Lock()
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        self._database_path.parent.mkdir(parents=True, exist_ok=True)
        return sqlite3.connect(self._database_path, timeout=5)

    def _initialize(self) -> None:
        with self._lock, self._connect() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS operation_metrics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    occurred_at TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    duration_ms REAL NOT NULL,
                    status TEXT NOT NULL,
                    fields_json TEXT NOT NULL
                )"""
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS operation_metrics_time_idx "
                "ON operation_metrics (occurred_at DESC)"
            )
            connection.execute(
                "DELETE FROM operation_metrics WHERE id NOT IN "
                "(SELECT id FROM operation_metrics ORDER BY id DESC LIMIT 50)"
            )

    def record(self, operation: str, duration_ms: float, fields: dict[str, object]) -> None:
        status = str(fields.get("status", "complete"))
        with self._lock, self._connect() as connection:
            connection.execute(
                "INSERT INTO operation_metrics "
                "(occurred_at, operation, duration_ms, status, fields_json) "
                "VALUES (?, ?, ?, ?, ?)",
                (
                    datetime.now(timezone.utc).isoformat(),
                    operation,
                    duration_ms,
                    status,
                    json.dumps(fields, ensure_ascii=False),
                ),
            )
            connection.execute(
                "DELETE FROM operation_metrics WHERE id NOT IN "
                "(SELECT id FROM operation_metrics ORDER BY id DESC LIMIT 50)"
            )

    def snapshot(self) -> dict[str, Any]:
        with self._lock, self._connect() as connection:
            total = connection.execute(
                "SELECT COUNT(*), COALESCE(SUM(status = 'failed'), 0), "
                "COALESCE(AVG(duration_ms), 0) FROM operation_metrics"
            ).fetchone()
            rows = connection.execute(
                "SELECT operation, COUNT(*), COALESCE(AVG(duration_ms), 0) "
                "FROM operation_metrics GROUP BY operation ORDER BY operation"
            ).fetchall()
            numeric = connection.execute(
                "SELECT COALESCE(SUM(CAST(json_extract(fields_json, '$.document_count') AS INTEGER)), 0), "
                "COALESCE(SUM(CAST(json_extract(fields_json, '$.chunk_count') AS INTEGER)), 0), "
                "COALESCE(SUM(CAST(json_extract(fields_json, '$.candidate_count') AS INTEGER)), 0), "
                "COALESCE(SUM(CAST(json_extract(fields_json, '$.result_count') AS INTEGER)), 0), "
                "COALESCE(AVG(CAST(json_extract(fields_json, '$.top_similarity') AS REAL)), 0) "
                "FROM operation_metrics"
            ).fetchone()
            recent = connection.execute(
                "SELECT occurred_at, operation, duration_ms, status, fields_json "
                "FROM operation_metrics ORDER BY id DESC LIMIT 50"
            ).fetchall()
        return {
            "total_events": total[0],
            "failed_events": total[1],
            "average_duration_ms": round(total[2], 2),
            "documents_processed": numeric[0],
            "chunks_processed": numeric[1],
            "retrieved_candidates": numeric[2],
            "retrieved_results": numeric[3],
            "average_top_similarity": round(numeric[4], 3),
            "operations": tuple(
                {"name": row[0], "count": row[1], "average_duration_ms": round(row[2], 2)}
                for row in rows
            ),
            "recent_events": tuple(
                {
                    "occurred_at": row[0],
                    "operation": row[1],
                    "duration_ms": round(row[2], 2),
                    "status": row[3],
                    "fields": json.loads(row[4]),
                }
                for row in recent
            ),
        }
