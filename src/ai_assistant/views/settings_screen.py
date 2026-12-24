"""Settings index with links to focused configuration pages."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from ai_assistant.components.settings import build_settings_navigation_tile
from ai_assistant.theme import ThemePalette


def build_settings_screen(
    palette: ThemePalette,
    *,
    on_back: Callable,
    on_open_ocr: Callable,
    on_open_embedding_model: Callable,
) -> ft.Container:
    """Build a settings menu that links to the OCR and embedding pages."""
    return ft.Container(
        expand=True,
        padding=ft.Padding(18, 14, 18, 16),
        bgcolor=palette.background,
        content=ft.Column(
            expand=True,
            spacing=14,
            controls=[
                ft.Row(
                    spacing=8,
                    controls=[
                        ft.IconButton(
                            icon=ft.Icons.ARROW_BACK,
                            tooltip="На головну",
                            icon_color=palette.text,
                            on_click=on_back,
                        ),
                        ft.Text(
                            "Налаштування",
                            size=21,
                            weight=ft.FontWeight.W_700,
                            color=palette.text,
                        ),
                    ],
                ),
                ft.Text(
                    "Оберіть розділ, який потрібно налаштувати.",
                    size=11,
                    color=palette.muted_text,
                ),
                build_settings_navigation_tile(
                    "OCR",
                    "Рушій Tesseract і мовні набори для сканованих PDF.",
                    ft.Icons.DOCUMENT_SCANNER_OUTLINED,
                    palette,
                    on_click=on_open_ocr,
                ),
                build_settings_navigation_tile(
                    "Embedding Model",
                    "Ключ OpenAI для створення embeddings документів.",
                    ft.Icons.KEY_OUTLINED,
                    palette,
                    on_click=on_open_embedding_model,
                ),
            ],
        ),
    )
