"""Registry for interchangeable OCR providers."""

from collections.abc import Callable

from ai_assistant.services.ingestion.ocr.base import OcrProvider
from ai_assistant.services.ingestion.ocr.tesseract import TesseractOcrProvider
from ai_assistant.services.settings import OcrSettings

OcrProviderBuilder = Callable[[OcrSettings], OcrProvider]


class OcrProviderFactory:
    """Resolve OCR adapters by a stable provider name from app settings."""

    def __init__(self) -> None:
        self._provider_builders: dict[str, OcrProviderBuilder] = {
            "tesseract": TesseractOcrProvider,
        }

    def register(self, provider_name: str, builder: OcrProviderBuilder) -> None:
        normalized_name = provider_name.strip().lower()
        if not normalized_name:
            raise ValueError("Назва OCR-провайдера не може бути порожньою.")
        self._provider_builders[normalized_name] = builder

    def create(self, settings: OcrSettings) -> OcrProvider:
        provider_builder = self._provider_builders.get(
            settings.provider_name.strip().lower()
        )
        if provider_builder is None:
            available_providers = ", ".join(sorted(self._provider_builders))
            raise RuntimeError(
                f"OCR-провайдер '{settings.provider_name}' не зареєстровано. "
                f"Доступні провайдери: {available_providers}."
            )
        return provider_builder(settings)


_default_provider_factory = OcrProviderFactory()


def register_ocr_provider(provider_name: str, builder: OcrProviderBuilder) -> None:
    """Register another adapter for the application's provider factory."""
    _default_provider_factory.register(provider_name, builder)


def create_ocr_provider(settings: OcrSettings) -> OcrProvider:
    """Create the configured OCR adapter from the built-in provider registry."""
    return _default_provider_factory.create(settings)
