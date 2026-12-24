"""Replaceable local OCR provider implementations."""

from ai_assistant.services.ingestion.ocr.base import OcrProvider
from ai_assistant.services.ingestion.ocr.factory import (
    OcrProviderFactory,
    create_ocr_provider,
    register_ocr_provider,
)
from ai_assistant.services.ingestion.ocr.tesseract import TesseractOcrProvider

__all__ = [
    "OcrProvider",
    "OcrProviderFactory",
    "TesseractOcrProvider",
    "create_ocr_provider",
    "register_ocr_provider",
]
