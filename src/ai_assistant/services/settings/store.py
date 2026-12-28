"""Load and save non-secret application settings in the user config folder."""

from __future__ import annotations

import json
import os
from pathlib import Path

from ai_assistant.services.settings.models import AppSettings, ObserverSettings, OcrSettings


class SettingsStore:
    """Persist application preferences without storing secrets or document data."""

    def __init__(self, settings_path: Path | None = None) -> None:
        self._settings_path = settings_path or self._default_settings_path()

    @staticmethod
    def _default_settings_path() -> Path:
        if os.name == "nt":
            base_directory = Path(os.environ.get("APPDATA", Path.home()))
            return base_directory / "AI Knowledge Assistant" / "settings.json"

        base_directory = Path(
            os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")
        )
        return base_directory / "ai-knowledge-assistant" / "settings.json"

    def load(self) -> AppSettings:
        if not self._settings_path.exists():
            return AppSettings()

        try:
            raw_settings = json.loads(self._settings_path.read_text(encoding="utf-8"))
            raw_ocr = raw_settings.get("ocr", {})
            raw_observer = raw_settings.get("observer", {})
            languages = raw_ocr.get("languages", ["ukr", "eng"])
            return AppSettings(
                language=(
                    str(raw_settings.get("language", "ua"))
                    if raw_settings.get("language", "ua") in {"ua", "us"}
                    else "ua"
                ),
                ocr=OcrSettings(
                    enabled=bool(raw_ocr.get("enabled", True)),
                    provider_name=str(raw_ocr.get("provider_name", "tesseract")),
                    executable_path=str(raw_ocr.get("executable_path", "")),
                    language_data_path=str(raw_ocr.get("language_data_path", "")),
                    languages=tuple(str(language) for language in languages),
                ),
                observer=ObserverSettings(
                    enabled=bool(raw_observer.get("enabled", False)),
                    url_override=str(raw_observer.get("url_override", "")),
                    workspace=str(raw_observer.get("workspace", "")),
                    project_name=str(raw_observer.get("project_name", "AI Knowledge Assistant")),
                ),
            )
        except (OSError, ValueError, TypeError, AttributeError):
            return AppSettings()

    def save(self, settings: AppSettings) -> None:
        self._settings_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {
            "language": settings.language if settings.language in {"ua", "us"} else "ua",
            "ocr": {
                "enabled": settings.ocr.enabled,
                "provider_name": settings.ocr.provider_name,
                "executable_path": settings.ocr.executable_path,
                "language_data_path": settings.ocr.language_data_path,
                "languages": list(settings.ocr.languages),
            },
            "observer": {
                "enabled": settings.observer.enabled,
                "url_override": settings.observer.url_override,
                "workspace": settings.observer.workspace,
                "project_name": settings.observer.project_name,
            },
        }
        temporary_path = self._settings_path.with_suffix(".tmp")
        temporary_path.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        temporary_path.replace(self._settings_path)
