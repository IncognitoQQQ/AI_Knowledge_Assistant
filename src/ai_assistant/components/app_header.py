"""Brand header and top-level action buttons."""

from collections.abc import Callable

import flet as ft

from ai_assistant.i18n import Translations
from ai_assistant.theme import ThemePalette


def _build_header_action(
    icon: ft.IconData,
    label: str,
    palette: ThemePalette,
    on_click: Callable | None = None,
) -> ft.IconButton:
    return ft.IconButton(
        icon=icon,
        tooltip=label,
        icon_size=19,
        icon_color=palette.muted_text,
        hover_color=palette.surface_alt,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=12)),
        on_click=on_click,
    )


def build_app_header(
    palette: ThemePalette,
    *,
    is_dark: bool,
    translations: Translations,
    on_toggle_theme: Callable,
    on_open_settings: Callable,
    on_open_history: Callable | None = None,
) -> ft.Row:
    """Build the brand area and the top-level action icons."""
    brand = ft.Row(
        spacing=10,
        controls=[
            ft.Container(
                width=34,
                height=34,
                alignment=ft.Alignment.CENTER,
                border_radius=11,
                bgcolor=palette.accent_surface,
                content=ft.Icon(ft.Icons.AUTO_AWESOME, size=18, color=palette.accent),
            ),
            ft.Column(
                spacing=0,
                controls=[
                    ft.Text(
                        "Knowledge",
                        size=14,
                        weight=ft.FontWeight.W_700,
                        color=palette.text,
                    ),
                    ft.Text(
                        translations("brand.assistant"),
                        size=9,
                        weight=ft.FontWeight.W_600,
                        color=palette.muted_text,
                        font_family="monospace",
                        style=ft.TextStyle(letter_spacing=1.1),
                    ),
                ],
            ),
        ],
    )

    actions = ft.Row(
        spacing=0,
        controls=[
            _build_header_action(
                ft.Icons.HISTORY,
                translations("header.history"),
                palette,
                on_click=on_open_history,
            ),
            _build_header_action(
                ft.Icons.SETTINGS_OUTLINED,
                translations("header.settings"),
                palette,
                on_click=on_open_settings,
            ),
            _build_header_action(
                ft.Icons.LIGHT_MODE if is_dark else ft.Icons.DARK_MODE,
                translations("header.theme"),
                palette,
                on_click=on_toggle_theme,
            ),
        ],
    )

    return ft.Row(
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=[brand, actions],
    )
