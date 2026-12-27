"""Attachment metadata and reusable attachment preview UI."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import flet as ft

from ai_assistant.i18n import Translations
from ai_assistant.services import InputKind, classify_file
from ai_assistant.theme import ThemePalette


ALLOWED_ATTACHMENT_EXTENSIONS = (
    "pdf",
    "txt",
    "bmp",
    "gif",
    "jpeg",
    "jpg",
    "png",
    "tif",
    "tiff",
    "webp",
)


@dataclass(frozen=True, slots=True)
class ChatAttachment:
    """A normalized file attachment from a picker or a desktop drop."""

    key: str
    name: str
    path: str | None = None
    size: int | None = None


def build_attachment_chip(
    attachment: ChatAttachment,
    palette: ThemePalette,
    translations: Translations,
    *,
    on_remove: Callable[[str], None],
) -> ft.Container:
    """Build a removable preview chip for one selected attachment."""
    classified_file = classify_file(attachment.name)
    icon = (
        ft.Icons.IMAGE_OUTLINED
        if classified_file.kind is InputKind.IMAGE
        else ft.Icons.DESCRIPTION_OUTLINED
    )
    size_label = _format_file_size(attachment.size, translations)

    return ft.Container(
        padding=ft.Padding(8, 5, 4, 5),
        border_radius=12,
        bgcolor=palette.surface_alt,
        border=ft.Border.all(1, palette.border),
        content=ft.Row(
            spacing=5,
            tight=True,
            controls=[
                ft.Icon(icon, size=14, color=palette.accent),
                ft.Column(
                    spacing=0,
                    controls=[
                        ft.Text(
                            attachment.name,
                            size=10,
                            color=palette.text,
                            max_lines=1,
                        ),
                        ft.Text(size_label, size=9, color=palette.muted_text),
                    ],
                ),
                ft.IconButton(
                    icon=ft.Icons.CLOSE,
                    tooltip=translations("attachment.remove"),
                    icon_size=13,
                    icon_color=palette.muted_text,
                    on_click=lambda _event, key=attachment.key: on_remove(key),
                ),
            ],
        ),
    )


def _format_file_size(size_in_bytes: int | None, translations: Translations) -> str:
    """Format a file size for a compact attachment preview."""
    if size_in_bytes is None:
        return translations("attachment.dropped")
    if size_in_bytes < 1_000_000:
        return f"{max(size_in_bytes, 1) / 1_000:.0f} KB"
    return f"{size_in_bytes / 1_000_000:.1f} MB"
