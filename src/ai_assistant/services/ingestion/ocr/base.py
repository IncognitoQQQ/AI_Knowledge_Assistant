"""Provider interface for OCR engines."""

from typing import Protocol


class OcrProvider(Protocol):
    """Recognize text from a rendered document page."""

    def is_available(self) -> bool: ...

    def available_languages(self) -> tuple[str, ...]: ...

    def recognize_page(self, image_data: bytes, languages: tuple[str, ...]) -> str: ...
