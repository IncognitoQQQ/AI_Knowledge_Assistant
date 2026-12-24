"""Load PDF and TXT documents into ordered text sections."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

import pypdfium2 as pdfium

from ai_assistant.services.ingestion.models import DocumentInput
from ai_assistant.services.ingestion.ocr import OcrProvider
from ai_assistant.services.settings import OcrSettings


@dataclass(frozen=True, slots=True)
class ExtractedSection:
    text: str
    page_number: int | None = None


class DocumentLoadingError(RuntimeError):
    """Raised when a document cannot be converted into indexable text."""


class PdfPageReader(Protocol):
    """Minimal PDF reader contract to keep loading testable."""

    def page_count(self, content: bytes) -> int: ...

    def extract_page_text(self, content: bytes, page_index: int) -> str: ...

    def render_page_image(self, content: bytes, page_index: int) -> bytes: ...


class PdfiumPageReader:
    """Read text and rasterize pages locally using PDFium."""

    @staticmethod
    def _open_document(content: bytes) -> pdfium.PdfDocument:
        return pdfium.PdfDocument(content)

    def page_count(self, content: bytes) -> int:
        with self._open_document(content) as document:
            return len(document)

    def extract_page_text(self, content: bytes, page_index: int) -> str:
        with self._open_document(content) as document:
            page = document[page_index]
            text_page = page.get_textpage()
            try:
                return text_page.get_text_bounded()
            finally:
                text_page.close()
                page.close()

    def render_page_image(self, content: bytes, page_index: int) -> bytes:
        with self._open_document(content) as document:
            page = document[page_index]
            bitmap = page.render(scale=2.5, grayscale=True)
            try:
                image_header = f"P5\n{bitmap.width} {bitmap.height}\n255\n".encode()
                pixel_rows = b"".join(
                    bytes(
                        bitmap.buffer[
                            row_index * bitmap.stride : row_index * bitmap.stride
                            + bitmap.width
                        ]
                    )
                    for row_index in range(bitmap.height)
                )
                return image_header + pixel_rows
            finally:
                bitmap.close()
                page.close()


class DocumentLoader:
    """Extract text and invoke OCR only for PDF pages with no usable text."""

    def __init__(
        self,
        ocr_provider: OcrProvider,
        ocr_settings: OcrSettings,
        pdf_reader: PdfPageReader | None = None,
    ) -> None:
        self._ocr_provider = ocr_provider
        self._ocr_settings = ocr_settings
        self._pdf_reader = pdf_reader or PdfiumPageReader()

    def load(self, document: DocumentInput, content: bytes) -> tuple[ExtractedSection, ...]:
        extension = Path(document.file_name).suffix.lower()
        if extension == ".txt":
            return self._load_text_file(content)
        if extension == ".pdf":
            return self._load_pdf(content)
        raise ValueError("Підтримуються лише PDF і TXT документи.")

    @staticmethod
    def _load_text_file(content: bytes) -> tuple[ExtractedSection, ...]:
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = content.decode("utf-8", errors="replace")
        if not text.strip():
            raise ValueError("Файл не містить тексту.")
        return (ExtractedSection(text=text),)

    def _load_pdf(self, content: bytes) -> tuple[ExtractedSection, ...]:
        sections: list[ExtractedSection] = []
        try:
            page_count = self._pdf_reader.page_count(content)
            for page_index in range(page_count):
                page_number = page_index + 1
                page_text = self._pdf_reader.extract_page_text(content, page_index)
                if not self._has_usable_text(page_text):
                    if not self._ocr_settings.enabled:
                        raise DocumentLoadingError(
                            f"Сторінка {page_number} не містить текстового шару, а OCR вимкнено."
                        )
                    page_image = self._pdf_reader.render_page_image(content, page_index)
                    page_text = self._ocr_provider.recognize_page(
                        page_image, self._ocr_settings.languages
                    )
                if page_text.strip():
                    sections.append(
                        ExtractedSection(text=page_text.strip(), page_number=page_number)
                    )
        except Exception as error:
            if isinstance(error, DocumentLoadingError):
                raise
            raise RuntimeError(f"Не вдалося завантажити PDF: {error}") from error

        if not sections:
            raise ValueError("У PDF не знайдено придатного для індексації тексту.")
        return tuple(sections)

    @staticmethod
    def _has_usable_text(text: str) -> bool:
        return any(character.isalnum() for character in text)
