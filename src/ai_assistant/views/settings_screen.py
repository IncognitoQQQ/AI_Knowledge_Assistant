"""Settings index with links to focused configuration pages."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from ai_assistant.components.settings import build_settings_navigation_tile
from ai_assistant.i18n import Translations
from ai_assistant.theme import ThemePalette


def build_settings_screen(
    palette: ThemePalette,
    *,
    on_back: Callable,
    on_open_ocr: Callable,
    on_open_embedding_model: Callable,
    on_open_language: Callable,
    on_open_observer: Callable,
    on_open_statistics: Callable,
    translations: Translations,
) -> ft.Container:
    """Build a settings menu that links to each configuration page."""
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
                            tooltip=translations("settings.back_home"),
                            icon_color=palette.text,
                            on_click=on_back,
                        ),
                        ft.Text(
                            translations("settings.title"),
                            size=21,
                            weight=ft.FontWeight.W_700,
                            color=palette.text,
                        ),
                    ],
                ),
                ft.Text(
                    translations("settings.choose"),
                    size=11,
                    color=palette.muted_text,
                ),
                build_settings_navigation_tile(
                    translations("settings.language"),
                    translations("settings.language_description"),
                    ft.Icons.LANGUAGE,
                    palette,
                    on_click=on_open_language,
                ),
                build_settings_navigation_tile(
                    "OCR",
                    translations("settings.ocr_description"),
                    ft.Icons.DOCUMENT_SCANNER_OUTLINED,
                    palette,
                    on_click=on_open_ocr,
                ),
                build_settings_navigation_tile(
                    translations("settings.embedding.title"),
                    translations("settings.embedding_description"),
                    ft.Icons.KEY_OUTLINED,
                    palette,
                    on_click=on_open_embedding_model,
                ),
                build_settings_navigation_tile(
                    translations("settings.observer.title"),
                    translations("settings.observer_description"),
                    ft.Icons.MONITOR_HEART_OUTLINED,
                    palette,
                    on_click=on_open_observer,
                ),
                build_settings_navigation_tile(
                    translations("settings.statistics.title"),
                    translations("settings.statistics_description"),
                    ft.Icons.QUERY_STATS,
                    palette,
                    on_click=on_open_statistics,
                ),
            ],
        ),
    )
