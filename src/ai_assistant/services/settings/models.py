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
    observer: "ObserverSettings" = field(default_factory=lambda: ObserverSettings())


@dataclass(frozen=True, slots=True)
class ObserverSettings:
    enabled: bool = False
    url_override: str = ""
    workspace: str = ""
    project_name: str = "AI Knowledge Assistant"
