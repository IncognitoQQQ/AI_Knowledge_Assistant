"""Navigation tiles used by the settings index page."""

import flet as ft

from ai_assistant.theme import ThemePalette


def build_settings_navigation_tile(
    title: str,
    description: str,
    icon: str,
    palette: ThemePalette,
    *,
    on_click,
) -> ft.Container:
    """Build a clickable row that opens one settings subpage."""
    return ft.Container(
        padding=ft.Padding(14, 12, 12, 12),
        border_radius=14,
        bgcolor=palette.surface,
        border=ft.Border.all(1, palette.border),
        ink=True,
        on_click=on_click,
        content=ft.Row(
            spacing=12,
            controls=[
                ft.Container(
                    width=38,
                    height=38,
                    border_radius=12,
                    bgcolor=palette.surface_alt,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Icon(icon, size=19, color=palette.accent),
                ),
                ft.Column(
                    spacing=3,
                    expand=True,
                    controls=[
                        ft.Text(
                            title,
                            size=13,
                            weight=ft.FontWeight.W_600,
                            color=palette.text,
                        ),
                        ft.Text(description, size=10, color=palette.muted_text),
                    ],
                ),
                ft.Icon(ft.Icons.CHEVRON_RIGHT, size=18, color=palette.muted_text),
            ],
        ),
    )
