
"""Tests for semantic chunker."""
from __future__ import annotations

import unittest

from ai_assistant.services.ingestion.semantic_chunker import SemanticChunker


class TestSemanticChunker(unittest.TestCase):

    def test_split_long_paragraph_preserves_sentence_order(self):
        """Ensure splitting a long paragraph preserves sentence order."""
        chunker = SemanticChunker(target_token_count=10)

        paragraph = (
            "FIRST_SENTENCE. "
            + "SECOND_SENTENCE " * 100
        )

        pieces = chunker._split_long_paragraph(paragraph)
        result = " ".join(pieces)

        self.assertLess(
            result.index("FIRST_SENTENCE"),
            result.index("SECOND_SENTENCE"),
        )
