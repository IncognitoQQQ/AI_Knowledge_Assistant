"""Content hashing for idempotent document ingestion."""

from __future__ import annotations

import hashlib


def sha256_bytes(content: bytes) -> str:
    """Return the lowercase SHA-256 digest for document bytes."""
    return hashlib.sha256(content).hexdigest()
