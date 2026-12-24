"""Local OCR adapter backed by the Tesseract command-line engine."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from ai_assistant.services.settings import OcrSettings


class TesseractOcrProvider:
    """Run Tesseract locally and use the selected local traineddata files."""

    def __init__(self, settings: OcrSettings) -> None:
        self._settings = settings

    @property
    def executable_path(self) -> str:
        configured_path = self._settings.executable_path.strip()
        if configured_path:
            return configured_path
        return shutil.which("tesseract") or ""

    def is_available(self) -> bool:
        executable = self.executable_path
        return bool(executable and Path(executable).is_file())

    def available_languages(self) -> tuple[str, ...]:
        data_directory = Path(self._settings.language_data_path).expanduser()
        if not data_directory.is_dir():
            return ()
        return tuple(sorted(path.stem for path in data_directory.glob("*.traineddata")))

    def recognize_page(self, image_data: bytes, languages: tuple[str, ...]) -> str:
        if not self.is_available():
            raise RuntimeError(
                "Tesseract не знайдено. Встановіть його або вкажіть шлях у налаштуваннях OCR."
            )
        if not languages:
            raise RuntimeError("Оберіть щонайменше одну мову OCR у налаштуваннях.")

        data_directory = Path(self._settings.language_data_path).expanduser()
        available_languages = set(self.available_languages())
        missing_languages = sorted(set(languages) - available_languages)
        if missing_languages:
            raise RuntimeError(
                "Не знайдено мовні дані Tesseract: " + ", ".join(missing_languages)
            )

        command = [
            self.executable_path,
            "stdin",
            "stdout",
            "--tessdata-dir",
            str(data_directory),
            "--psm",
            "3",
            "-l",
            "+".join(languages),
        ]
        try:
            completed = subprocess.run(
                command,
                input=image_data,
                capture_output=True,
                check=False,
                timeout=120,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise RuntimeError(f"Не вдалося виконати локальний OCR: {error}") from error

        if completed.returncode != 0:
            details = completed.stderr.decode("utf-8", errors="replace").strip()
            raise RuntimeError(details or "Tesseract завершився з помилкою.")
        return completed.stdout.decode("utf-8", errors="replace").strip()
