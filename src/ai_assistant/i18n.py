"""File based translations for the desktop interface."""

from __future__ import annotations

import json
from importlib.resources import files


SUPPORTED_LANGUAGES = ("ua", "us")


class Translations:
    """A loaded locale catalog with formatting support."""

    def __init__(self, language: str = "ua") -> None:
        self.language = language if language in SUPPORTED_LANGUAGES else "ua"
        locale_file = files("ai_assistant").joinpath(
            "locales", f"{self.language}.json"
        )
        self._messages: dict[str, str] = json.loads(locale_file.read_text(encoding="utf-8"))

    def __call__(self, key: str, **values: object) -> str:
        message = self._messages.get(key, key)
        return message.format(**values)
