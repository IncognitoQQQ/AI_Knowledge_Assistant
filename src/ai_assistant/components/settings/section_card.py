"""Shared card styling for grouped application settings."""

import flet as ft

from ai_assistant.theme import ThemePalette


def build_settings_section(
    title: str,
    description: str,
    palette: ThemePalette,
    controls: list[ft.Control],
) -> ft.Container:
    """Build one titled section for the settings screen."""
    return ft.Container(
        padding=16,
        border_radius=16,
        bgcolor=palette.surface,
        border=ft.Border.all(1, palette.border),
        content=ft.Column(
            spacing=10,
            controls=[
                ft.Text(title, size=15, weight=ft.FontWeight.W_700, color=palette.text),
                ft.Text(description, size=11, color=palette.muted_text),
                *controls,
            ],
        ),
    )
