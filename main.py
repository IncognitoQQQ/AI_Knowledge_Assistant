"""Desktop application entry point."""

import asyncio
import sys
from pathlib import Path

import flet as ft

SOURCE_DIRECTORY = Path(__file__).resolve().parent / "src"
if str(SOURCE_DIRECTORY) not in sys.path:
    sys.path.insert(0, str(SOURCE_DIRECTORY))

from ai_assistant.application import DesktopApplication


def run_application() -> None:
    """Start Flet with an event loop supported by async PostgreSQL on Windows."""
    application = DesktopApplication()
    if sys.platform == "win32":
        with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
            runner.run(ft.run_async(application.run))
        return
    ft.run(application.run)


if __name__ == "__main__":
    run_application()
