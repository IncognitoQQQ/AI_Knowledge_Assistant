"""Typed configuration values used by ingestion and settings UI."""

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class OcrSettings:
    enabled: bool = True
    provider_name: str = "tesseract"
    executable_path: str = ""
    language_data_path: str = ""
    languages: tuple[str, ...] = ("ukr", "eng")


@dataclass(frozen=True, slots=True)
class AppSettings:
    ocr: OcrSettings = field(default_factory=OcrSettings)
    language: str = "ua"
