"""Unit tests for the in-memory ingestion stages."""

from __future__ import annotations

import asyncio
import tempfile
import threading
import time
import unittest
from types import SimpleNamespace
from pathlib import Path
from unittest.mock import patch

from ai_assistant.services.ingestion.document_loader import (
    DocumentLoader,
    ExtractedSection,
    PdfiumPageReader,
)
from ai_assistant.services.ingestion.embeddings import OpenAIEmbeddingProvider
from ai_assistant.services.ingestion.factory import create_ingestion_service
from ai_assistant.services.ingestion.models import (
    DocumentInput,
    IngestionStatus,
    TextChunk,
)
from ai_assistant.services.ingestion.ocr import (
    OcrProviderFactory,
    TesseractOcrProvider,
)
from ai_assistant.services.ingestion.semantic_chunker import SemanticChunker
from ai_assistant.services.ingestion.service import IngestionService
from ai_assistant.services.settings import OcrSettings, SettingsStore


class FakePdfPageReader:
    """Supply deterministic native and scanned page content."""

    def __init__(self, page_texts: tuple[str, ...]) -> None:
        self.page_texts = page_texts
        self.rendered_pages: list[int] = []

    def page_count(self, content: bytes) -> int:
        return len(self.page_texts)

    def extract_page_text(self, content: bytes, page_index: int) -> str:
        return self.page_texts[page_index]

    def render_page_image(self, content: bytes, page_index: int) -> bytes:
        self.rendered_pages.append(page_index)
        return f"page-{page_index}".encode()


class FakeOcrProvider:
    def __init__(self) -> None:
        self.received_images: list[bytes] = []

    def is_available(self) -> bool:
        return True

    def available_languages(self) -> tuple[str, ...]:
        return ("eng", "ukr")

    def recognize_page(self, image_png: bytes, languages: tuple[str, ...]) -> str:
        self.received_images.append(image_png)
        return "Текст розпізнано локально."


class FakeEmbeddingProvider:
    async def embed_texts(self, texts: tuple[str, ...]) -> tuple[tuple[float, ...], ...]:
        return tuple((float(index), 1.0) for index, _text in enumerate(texts))


class IngestionTests(unittest.TestCase):
    def test_ocr_provider_factory_accepts_an_alternative_adapter(self) -> None:
        provider_factory = OcrProviderFactory()
        provider_factory.register("test-local", lambda _settings: FakeOcrProvider())

        provider = provider_factory.create(OcrSettings(provider_name="test-local"))

        self.assertIsInstance(provider, FakeOcrProvider)

    def test_tesseract_provider_lists_replaceable_language_models(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "ukr.traineddata").touch()
            Path(directory, "eng.traineddata").touch()
            provider = TesseractOcrProvider(
                OcrSettings(language_data_path=directory)
            )
            available_languages = provider.available_languages()

        self.assertEqual(available_languages, ("eng", "ukr"))

    def test_tesseract_provider_reports_missing_local_engine(self) -> None:
        provider = TesseractOcrProvider(
            OcrSettings(executable_path="missing-tesseract.exe")
        )

        with self.assertRaisesRegex(RuntimeError, "Tesseract не знайдено"):
            provider.recognize_page(b"P5\n1 1\n255\n\x00", ("eng",))

    def test_loader_uses_ocr_only_for_scanned_pdf_pages(self) -> None:
        pdf_reader = FakePdfPageReader(("Текстова сторінка", " ", "Ще текст"))
        ocr_provider = FakeOcrProvider()
        settings = OcrSettings(languages=("ukr", "eng"))
        document_loader = DocumentLoader(ocr_provider, settings, pdf_reader)

        sections = document_loader.load(DocumentInput("sample.pdf", "sample.pdf"), b"pdf")

        self.assertEqual([section.page_number for section in sections], [1, 2, 3])
        self.assertEqual(pdf_reader.rendered_pages, [1])
        self.assertEqual(ocr_provider.received_images, [b"page-1"])
        self.assertEqual(sections[1].text, "Текст розпізнано локально.")

    def test_loader_reports_scan_when_ocr_is_disabled(self) -> None:
        pdf_reader = FakePdfPageReader(("",))
        document_loader = DocumentLoader(
            FakeOcrProvider(), OcrSettings(enabled=False), pdf_reader
        )

        with self.assertRaisesRegex(RuntimeError, "OCR вимкнено"):
            document_loader.load(DocumentInput("scan.pdf", "scan.pdf"), b"pdf")

    def test_txt_loader_returns_utf8_document_text(self) -> None:
        document_loader = DocumentLoader(FakeOcrProvider(), OcrSettings())

        sections = document_loader.load(
            DocumentInput("notes.txt", "notes.txt"), "Український текст.".encode("utf-8")
        )

        self.assertEqual(sections, (ExtractedSection("Український текст."),))

    def test_pdfium_reads_native_text_and_renders_blank_scan_page(self) -> None:
        pdf_content = _build_minimal_pdf(
            (
                b"BT /F1 20 Tf 72 700 Td (This is native text) Tj ET",
                b"",
            )
        )
        pdf_reader = PdfiumPageReader()

        self.assertEqual(pdf_reader.page_count(pdf_content), 2)
        self.assertIn("This is native text", pdf_reader.extract_page_text(pdf_content, 0))
        self.assertTrue(pdf_reader.render_page_image(pdf_content, 1).startswith(b"P5\n"))

    def test_chunker_preserves_page_references_and_respects_token_limit(self) -> None:
        section = ExtractedSection(
            text="Заголовок\n\n" + "коротке речення. " * 200,
            page_number=4,
        )
        chunker = SemanticChunker(target_token_count=120)

        chunks = chunker.chunk((section,))

        self.assertGreater(len(chunks), 1)
        self.assertTrue(all(chunk.page_numbers == (4,) for chunk in chunks))
        self.assertEqual([chunk.chunk_index for chunk in chunks], list(range(len(chunks))))

    def test_ingestion_hashes_and_skips_duplicate_files_in_one_batch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            first_path = Path(directory, "first.txt")
            second_path = Path(directory, "copy.txt")
            first_path.write_text("Зміст документа.", encoding="utf-8")
            second_path.write_text("Зміст документа.", encoding="utf-8")
            service = IngestionService(
                FakeDocumentLoader(), SemanticChunker(), FakeEmbeddingProvider()
            )

            results = asyncio.run(
                service.ingest_files(
                    (
                        DocumentInput(first_path.name, str(first_path)),
                        DocumentInput(second_path.name, str(second_path)),
                    )
                )
            )

        self.assertEqual(results[0].status, IngestionStatus.COMPLETE)
        self.assertEqual(results[1].status, IngestionStatus.DUPLICATE)
        self.assertEqual(results[0].sha256, results[1].sha256)
        self.assertEqual(len(results[0].chunks), len(results[0].embeddings))

    def test_ingestion_returns_individual_error_for_missing_file(self) -> None:
        service = IngestionService(
            FakeDocumentLoader(), SemanticChunker(), FakeEmbeddingProvider()
        )

        results = asyncio.run(
            service.ingest_files((DocumentInput("missing.txt", "missing.txt"),))
        )

        self.assertEqual(results[0].status, IngestionStatus.FAILED)
        self.assertIn("недоступний", results[0].error.message)

    def test_ingestion_returns_embedding_provider_errors_per_file(self) -> None:
        class FailedEmbeddingProvider:
            async def embed_texts(
                self, texts: tuple[str, ...]
            ) -> tuple[tuple[float, ...], ...]:
                raise ConnectionError("API недоступний.")

        with tempfile.TemporaryDirectory() as directory:
            file_path = Path(directory, "offline.txt")
            file_path.write_text("Текст документа.", encoding="utf-8")
            service = IngestionService(
                FakeDocumentLoader(), SemanticChunker(), FailedEmbeddingProvider()
            )
            results = asyncio.run(
                service.ingest_files((DocumentInput(file_path.name, str(file_path)),))
            )

        self.assertEqual(results[0].status, IngestionStatus.FAILED)
        self.assertEqual(results[0].error.message, "API недоступний.")

    def test_ingestion_chunking_does_not_block_the_event_loop(self) -> None:
        chunking_started = threading.Event()
        chunking_finished = threading.Event()
        semantic_chunker = SemanticChunker()
        original_chunk = semantic_chunker.chunk

        def slow_chunk(
            sections: tuple[ExtractedSection, ...],
        ) -> tuple[TextChunk, ...]:
            chunking_started.set()
            time.sleep(0.05)
            try:
                return original_chunk(sections)
            finally:
                chunking_finished.set()

        semantic_chunker.chunk = slow_chunk

        async def run_ingestion() -> bool:
            with tempfile.TemporaryDirectory() as directory:
                file_path = Path(directory, "document.txt")
                file_path.write_text("Document text.", encoding="utf-8")
                service = IngestionService(
                    FakeDocumentLoader(), semantic_chunker, FakeEmbeddingProvider()
                )
                ingestion = asyncio.create_task(
                    service.ingest_files(
                        (DocumentInput(file_path.name, str(file_path)),)
                    )
                )
                await asyncio.to_thread(chunking_started.wait, 1)
                chunking_was_running = not chunking_finished.is_set()
                await ingestion
                return chunking_was_running

        self.assertTrue(asyncio.run(run_ingestion()))

    def test_openai_embedding_provider_batches_and_preserves_order(self) -> None:
        class FakeEmbeddingClient:
            def __init__(self) -> None:
                self.embeddings = self
                self.batch_sizes: list[int] = []

            async def create(self, model: str, input: list[str]):
                self.batch_sizes.append(len(input))
                return SimpleNamespace(
                    data=[
                        SimpleNamespace(index=index, embedding=[float(index)])
                        for index in reversed(range(len(input)))
                    ]
                )

            async def close(self) -> None:
                return None

        fake_client = FakeEmbeddingClient()
        with patch(
            "ai_assistant.services.ingestion.embeddings.AsyncOpenAI",
            return_value=fake_client,
        ):
            provider = OpenAIEmbeddingProvider("test-key")
            embeddings = asyncio.run(
                provider.embed_texts(tuple(f"chunk {index}" for index in range(105)))
            )
            asyncio.run(provider.close())

        self.assertEqual(fake_client.batch_sizes, [100, 5])
        self.assertEqual(embeddings[0], (0.0,))
        self.assertEqual(embeddings[100], (0.0,))

    def test_ingestion_factory_requires_an_api_key(self) -> None:
        class EmptyCredentialStore:
            def read(self, name: str) -> str | None:
                return None

            def save(self, name: str, secret: str) -> None:
                return None

            def delete(self, name: str) -> None:
                return None

        with tempfile.TemporaryDirectory() as directory:
            settings_store = SettingsStore(Path(directory, "settings.json"))

            with self.assertRaisesRegex(RuntimeError, "OpenAI API key"):
                create_ingestion_service(settings_store, EmptyCredentialStore())

    def test_settings_store_persists_ocr_preferences_without_api_key(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings_path = Path(directory, "settings.json")
            store = SettingsStore(settings_path)
            settings = store.load()
            updated = settings.__class__(
                ocr=OcrSettings(
                    enabled=False,
                    executable_path="C:/Tesseract/tesseract.exe",
                    language_data_path="C:/Tesseract/tessdata",
                    languages=("ukr",),
                )
            )
            store.save(updated)

            loaded = store.load()
            serialized_content = settings_path.read_text(encoding="utf-8")

        self.assertEqual(loaded, updated)
        self.assertNotIn("api_key", serialized_content)

    def test_settings_page_builds_ocr_and_embedding_navigation(self) -> None:
        from ai_assistant.theme import get_palette
        from ai_assistant.views.settings_screen import build_settings_screen

        screen = build_settings_screen(
            get_palette(is_dark=True),
            on_back=lambda _event: None,
            on_open_ocr=lambda _event: None,
            on_open_embedding_model=lambda _event: None,
        )

        self.assertEqual(len(screen.content.controls), 4)
        self.assertEqual(
            screen.content.controls[2].content.controls[1].controls[0].value, "OCR"
        )
        self.assertEqual(
            screen.content.controls[3].content.controls[1].controls[0].value,
            "Embedding Model",
        )


class FakeDocumentLoader:
    def load(self, document: DocumentInput, content: bytes) -> tuple[ExtractedSection, ...]:
        return (ExtractedSection(text=content.decode("utf-8")),)


def _build_minimal_pdf(page_contents: tuple[bytes, ...]) -> bytes:
    page_ids = tuple(3 + page_index for page_index in range(len(page_contents)))
    font_id = 3 + len(page_contents)
    first_content_id = font_id + 1
    objects: dict[int, bytes] = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: (
            f"<< /Type /Pages /Kids [{' '.join(f'{page_id} 0 R' for page_id in page_ids)}] "
            f"/Count {len(page_ids)} >>"
        ).encode(),
        font_id: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    }
    for page_index, page_content in enumerate(page_contents):
        page_id = page_ids[page_index]
        content_id = first_content_id + page_index
        objects[page_id] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> "
            f"/Contents {content_id} 0 R >>"
        ).encode()
        objects[content_id] = (
            f"<< /Length {len(page_content)} >>\nstream\n".encode()
            + page_content
            + b"\nendstream"
        )

    pdf_bytes = bytearray(b"%PDF-1.4\n")
    object_offsets = [0]
    for object_id in range(1, max(objects) + 1):
        object_offsets.append(len(pdf_bytes))
        pdf_bytes.extend(
            f"{object_id} 0 obj\n".encode()
            + objects[object_id]
            + b"\nendobj\n"
        )
    xref_offset = len(pdf_bytes)
    pdf_bytes.extend(f"xref\n0 {len(object_offsets)}\n0000000000 65535 f \n".encode())
    for object_offset in object_offsets[1:]:
        pdf_bytes.extend(f"{object_offset:010} 00000 n \n".encode())
    pdf_bytes.extend(
        f"trailer\n<< /Size {len(object_offsets)} /Root 1 0 R >>\n"
        f"startxref\n{xref_offset}\n%%EOF".encode()
    )
    return bytes(pdf_bytes)


if __name__ == "__main__":
    unittest.main()
