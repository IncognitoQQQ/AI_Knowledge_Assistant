"""Tests for structured operation logs and service tracing metadata."""

from __future__ import annotations

import json
import logging
import unittest
from contextlib import contextmanager
from io import StringIO

from ai_assistant.services.observability.service import (
    JsonLogFormatter,
    ObservabilityService,
)


class ObservabilityServiceTests(unittest.TestCase):
    def test_span_logs_duration_and_safe_metadata_as_json(self) -> None:
        stream = StringIO()
        logger = logging.getLogger("ai_assistant.observability")
        handler = logging.StreamHandler(stream)
        handler.setFormatter(JsonLogFormatter())
        logger.addHandler(handler)
        observability = ObservabilityService()
        try:
            with observability.span(
                "retrieval.vector_search", attributes={"candidate_limit": 20}
            ) as span:
                span.set_output(candidate_count=3)
        finally:
            logger.removeHandler(handler)

        record = json.loads(stream.getvalue())
        self.assertEqual(record["event"], "retrieval.vector_search")
        self.assertEqual(record["candidate_limit"], 20)
        self.assertEqual(record["candidate_count"], 3)
        self.assertGreaterEqual(record["duration_ms"], 0)
        self.assertNotIn("question", record)
        self.assertNotIn("document_text", record)

    def test_opik_context_manager_receives_operational_metadata_only(self) -> None:
        calls: list[dict[str, object]] = []

        class FakeSpan:
            def update(self, **fields: object) -> None:
                calls.append(fields)

        class FakeOpik:
            @staticmethod
            @contextmanager
            def start_as_current_span(**fields: object):
                calls.append(fields)
                yield FakeSpan()

        with ObservabilityService(FakeOpik).span(
            "ingestion.document", attributes={"file_type": ".pdf"}
        ) as span:
            span.set_output(status="complete", chunk_count=4)

        self.assertEqual(calls[0]["name"], "ingestion.document")
        self.assertEqual(calls[0]["metadata"], {"file_type": ".pdf"})
        self.assertEqual(calls[1]["output"]["chunk_count"], 4)

    def test_operation_error_is_marked_and_reraised(self) -> None:
        with self.assertRaisesRegex(ValueError, "bad input"):
            with ObservabilityService().span("retrieval.query"):
                raise ValueError("bad input")


if __name__ == "__main__":
    unittest.main()
