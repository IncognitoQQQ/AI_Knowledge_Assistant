"""Configuration and contracts for retrieving document evidence."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RetrievalConfig:
    """Controls candidate search, relevance filtering, and final result size."""

    candidate_limit: int = 5
    result_limit: int = 5
    minimum_similarity: float | None = None

    def __post_init__(self) -> None:
        if self.candidate_limit < 1:
            raise ValueError("Ліміт кандидатів має бути більшим за нуль.")
        if self.result_limit < 1:
            raise ValueError("Ліміт результатів має бути більшим за нуль.")
        if self.result_limit > self.candidate_limit:
            raise ValueError("Ліміт результатів не може перевищувати ліміт кандидатів.")
        if self.minimum_similarity is not None and not (
            -1.0 <= self.minimum_similarity <= 1.0
        ):
            raise ValueError("Мінімальна схожість має бути в діапазоні від -1 до 1.")
