"""Conversation message models and transcript UI."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import flet as ft

from ai_assistant.i18n import Translations
from ai_assistant.services.answering.models import SourceCitation
from ai_assistant.theme import ThemePalette


@dataclass(frozen=True, slots=True)
class ChatMessage:
    """One user question or assistant response in the current session."""

    role: Literal["user", "assistant"]
    text: str
    sources: tuple[SourceCitation, ...] = ()


def create_chat_transcript() -> ft.Column:
    """Create the scrollable conversation panel used by the home screen."""
    return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=12, controls=[])


def update_chat_transcript(
    transcript: ft.Column,
    palette: ThemePalette,
    messages: list[ChatMessage],
    translations: Translations,
) -> None:
    """Refresh the conversation panel after a message is added."""
    if not messages:
        transcript.controls = [
            ft.Container(
                expand=True,
                alignment=ft.Alignment.CENTER,
                content=ft.Text(
                    translations("home.empty"),
                    size=12,
                    color=palette.subtle_text,
                    text_align=ft.TextAlign.CENTER,
                ),
            ),
        ]
    else:
        transcript.controls = [
            _build_message_bubble(message, palette, translations)
            for message in messages
        ]


def _build_message_bubble(
    message: ChatMessage, palette: ThemePalette, translations: Translations
) -> ft.Row:
    is_user_message = message.role == "user"
    bubble_color = palette.accent_surface if is_user_message else palette.surface
    text_color = palette.text
    content_controls: list[ft.Control] = [
        ft.Text(message.text, size=12, color=text_color, selectable=True)
    ]
    if message.sources:
        source_labels = [
            _format_source_label(source, translations) for source in message.sources
        ]
        content_controls.append(
            ft.Text(
                translations(
                    "home.source_label", sources="; ".join(source_labels)
                ),
                size=9,
                color=palette.muted_text,
                selectable=True,
            )
        )

    bubble = ft.Container(
        padding=12,
        border_radius=14,
        bgcolor=bubble_color,
        border=ft.Border.all(1, palette.border),
        content=ft.Column(spacing=6, tight=True, controls=content_controls),
    )
    return ft.Row(
        expand=True,
        controls=[
            ft.Container(
                expand=True,
                alignment=(
                    ft.Alignment.CENTER_RIGHT
                    if is_user_message
                    else ft.Alignment.CENTER_LEFT
                ),
                content=bubble,
            )
        ],
    )


def _format_source_label(source: SourceCitation, translations: Translations) -> str:
    page_label = (
        translations(
            "source.page",
            pages=", ".join(str(page) for page in source.page_numbers),
        )
        if source.page_numbers
        else ""
    )
    return f"[{source.number}] {source.file_name}{page_label}"
