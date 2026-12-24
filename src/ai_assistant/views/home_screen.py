"""Home screen composition from reusable application components."""

from collections.abc import Awaitable, Callable

import flet as ft

from ai_assistant.components import (
    ChatComposerState,
    build_app_header,
    build_chat_composer,
)
from ai_assistant.components.chat_messages import (
    create_chat_transcript,
    update_chat_transcript,
)
from ai_assistant.services.answering.models import AssistantAnswer
from ai_assistant.services.ingestion import DocumentIngestionResult, DocumentInput
from ai_assistant.theme import ThemePalette


def build_home_screen(
    page: ft.Page,
    palette: ThemePalette,
    *,
    is_dark: bool,
    on_toggle_theme: Callable,
    on_open_settings: Callable,
    file_picker: ft.FilePicker,
    composer_state: ChatComposerState,
    on_ingest: Callable[
        [tuple[DocumentInput, ...]], Awaitable[tuple[DocumentIngestionResult, ...]]
    ],
    on_answer: Callable[[str], Awaitable[AssistantAnswer]],
) -> ft.Container:
    """Compose the greeting, conversation, and document question composer."""
    header = build_app_header(
        palette,
        is_dark=is_dark,
        on_toggle_theme=on_toggle_theme,
        on_open_settings=on_open_settings,
    )
    greeting = ft.Column(
        spacing=7,
        controls=[
            ft.Text("Вітаю!", size=27, weight=ft.FontWeight.W_700, color=palette.text),
            ft.Text(
                "З чим допомогти сьогодні? Запитайте про свої документи або попросіть короткий огляд.",
                size=13,
                color=palette.muted_text,
                max_lines=2,
            ),
        ],
    )
    chat_transcript = create_chat_transcript()
    update_chat_transcript(chat_transcript, palette, composer_state.messages)
    chat_composer = build_chat_composer(
        page,
        palette,
        file_picker,
        composer_state,
        on_ingest,
        on_answer,
        chat_transcript,
    )

    return ft.Container(
        expand=True,
        padding=ft.Padding(20, 16, 20, 16),
        bgcolor=palette.background,
        content=ft.Column(
            spacing=0,
            expand=True,
            controls=[
                header,
                ft.Container(height=24),
                greeting,
                ft.Container(height=12),
                chat_transcript,
                ft.Container(height=10),
                ft.Row(
                    spacing=5,
                    controls=[
                        ft.Icon(ft.Icons.SHIELD_OUTLINED, size=13, color=palette.subtle_text),
                        ft.Text(
                            "Відповіді з посиланнями на джерела",
                            size=10,
                            color=palette.subtle_text,
                        ),
                    ],
                ),
                ft.Container(height=9),
                chat_composer,
            ],
        ),
    )
