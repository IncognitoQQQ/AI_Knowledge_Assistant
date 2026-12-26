"""Application observability with JSON logs and optional Opik traces.

Only operational metadata is sent to Opik. Document contents, file paths,
questions, and generated answers are deliberately excluded.
"""

from __future__ import annotations

import contextlib
import json
import logging
import os
import sys
import time
from collections.abc import Iterator, Mapping
from typing import Any


class JsonLogFormatter(logging.Formatter):
    """Format each log record as one machine-readable JSON object."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "timestamp": time.strftime(
                "%Y-%m-%dT%H:%M:%S", time.gmtime(record.created)
            )
            + f".{int(record.msecs):03d}Z",
            "level": record.levelname.lower(),
            "logger": record.name,
            "event": getattr(record, "event", record.getMessage()),
        }
        fields = getattr(record, "fields", None)
        if isinstance(fields, Mapping):
            payload.update(fields)
        if record.exc_info:
            payload["exception_type"] = record.exc_info[0].__name__
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def configure_structured_logging() -> None:
    """Install a single JSON stderr handler for application service logs."""
    logger = logging.getLogger("ai_assistant")
    if any(getattr(handler, "_ai_assistant_json", False) for handler in logger.handlers):
        return

    handler = logging.StreamHandler(sys.stderr)
    handler.setFormatter(JsonLogFormatter())
    handler._ai_assistant_json = True  # type: ignore[attr-defined]
    logger.addHandler(handler)
    logger.setLevel(os.getenv("AI_ASSISTANT_LOG_LEVEL", "INFO").upper())
    logger.propagate = False


class OperationSpan:
    """Collect safe output metadata for one operation span."""

    def __init__(self, opik_span: Any | None) -> None:
        self._opik_span = opik_span
        self._output: dict[str, object] = {}

    def set_output(self, **fields: object) -> None:
        """Attach non-sensitive operational fields to the span."""
        self._output.update(fields)
        if self._opik_span is not None:
            try:
                self._opik_span.update(output=dict(self._output))
            except Exception:
                logging.getLogger("ai_assistant.observability").warning(
                    "opik_span_update_failed", extra={"event": "opik_span_update_failed"}
                )

    @property
    def output(self) -> Mapping[str, object]:
        return self._output


class ObservabilityService:
    """Record structured lifecycle events and optional Opik spans."""

    def __init__(self, opik_module: Any | None = None) -> None:
        self._opik = opik_module
        self._logger = logging.getLogger("ai_assistant.observability")

    @contextlib.contextmanager
    def span(
        self, name: str, *, attributes: Mapping[str, object] | None = None
    ) -> Iterator[OperationSpan]:
        """Measure an operation and emit a safe structured completion event."""
        safe_attributes = dict(attributes or {})
        started_at = time.perf_counter()
        opik_context = contextlib.ExitStack()
        opik_span = None
        if self._opik is not None:
            try:
                opik_span = opik_context.enter_context(
                    self._opik.start_as_current_span(
                        name=name,
                        type="tool",
                        metadata=safe_attributes,
                    )
                )
            except Exception:
                opik_context.close()
                opik_context = contextlib.ExitStack()
                self._logger.warning(
                    "opik_span_start_failed", extra={"event": "opik_span_start_failed"}
                )

        operation = OperationSpan(opik_span)
        error_type: str | None = None
        try:
            yield operation
        except BaseException as error:
            error_type = type(error).__name__
            operation.set_output(status="failed", error_type=error_type)
            raise
        finally:
            duration_ms = round((time.perf_counter() - started_at) * 1000, 2)
            fields: dict[str, object] = {
                **safe_attributes,
                **operation.output,
                "duration_ms": duration_ms,
            }
            if error_type is not None:
                fields["error_type"] = error_type
            self._logger.info(name, extra={"event": name, "fields": fields})
            try:
                opik_context.close()
            except Exception:
                self._logger.warning(
                    "opik_span_finish_failed", extra={"event": "opik_span_finish_failed"}
                )


def _create_opik_module() -> Any | None:
    """Load Opik only when explicitly configured, avoiding SDK setup prompts."""
    if not (os.getenv("OPIK_API_KEY") or os.getenv("OPIK_URL_OVERRIDE")):
        return None
    try:
        import opik

        return opik
    except ImportError:
        logging.getLogger("ai_assistant.observability").warning(
            "opik_sdk_unavailable", extra={"event": "opik_sdk_unavailable"}
        )
        return None


_observability_service: ObservabilityService | None = None


def get_observability_service() -> ObservabilityService:
    """Return the configured process-wide observability service."""
    global _observability_service
    if _observability_service is None:
        configure_structured_logging()
        _observability_service = ObservabilityService(_create_opik_module())
    return _observability_service
