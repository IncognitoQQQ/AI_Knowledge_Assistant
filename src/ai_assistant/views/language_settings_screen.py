"""Settings page for choosing the application interface language."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from ai_assistant.i18n import Translations
from ai_assistant.theme import ThemePalette


def build_language_settings_screen(
    palette: ThemePalette,
    *,
    language: str,
    translations: Translations,
    on_back: Callable,
    on_change_language: Callable,
) -> ft.Container:
    """Build the standalone language preference page."""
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
                            tooltip=translations("settings.back_settings"),
                            icon_color=palette.text,
                            on_click=on_back,
                        ),
                        ft.Text(
                            translations("settings.language"),
                            size=21,
                            weight=ft.FontWeight.W_700,
                            color=palette.text,
                        ),
                    ],
                ),
                ft.Text(
                    translations("settings.language_description"),
                    size=11,
                    color=palette.muted_text,
                ),
                ft.Dropdown(
                    label=translations("settings.language"),
                    value=language,
                    options=[
                        ft.DropdownOption(
                            key="ua", text=translations("settings.language_ua")
                        ),
                        ft.DropdownOption(
                            key="us", text=translations("settings.language_us")
                        ),
                    ],
                    on_select=on_change_language,
                ),
            ],
        ),
    )
