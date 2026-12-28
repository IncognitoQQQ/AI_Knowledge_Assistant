"""Local conversation history with a plain text search field."""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime

import flet as ft

from ai_assistant.i18n import Translations
from ai_assistant.services.chat_history import ChatHistoryStore, ChatSummary
from ai_assistant.theme import ThemePalette


def build_history_screen(
    palette: ThemePalette,
    *,
    page: ft.Page,
    chat_store: ChatHistoryStore,
    translations: Translations,
    on_back: Callable,
    on_new_chat: Callable,
    on_open_chat: Callable[[str], None],
) -> ft.Container:
    """Show stored chats and filter them by literal text on the device."""
    page_content = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=10)
    search_field = ft.TextField(
        hint_text=translations("history.search_hint"),
        prefix_icon=ft.Icons.SEARCH,
        border_radius=12,
        bgcolor=palette.surface,
        border_color=palette.border,
        focused_border_color=palette.accent,
        color=palette.text,
        text_size=13,
        on_change=lambda _event: render_results(update=True),
    )

    header = ft.Row(
        controls=[
            ft.IconButton(icon=ft.Icons.ARROW_BACK, on_click=on_back),
            ft.Text(
                translations("history.title"),
                size=21,
                weight=ft.FontWeight.W_700,
                color=palette.text,
                expand=True,
            ),
            ft.IconButton(
                icon=ft.Icons.ADD,
                tooltip=translations("history.new_chat"),
                on_click=on_new_chat,
            ),
        ]
    )
    search_help = ft.Text(
        translations("history.search_help"), size=10, color=palette.muted_text
    )

    def build_chat_row(chat: ChatSummary) -> ft.Container:
        try:
            updated_at = datetime.fromisoformat(chat.updated_at).astimezone()
            updated_label = updated_at.strftime("%Y-%m-%d %H:%M")
        except ValueError:
            updated_label = chat.updated_at
        preview = " ".join(chat.preview.split())
        if len(preview) > 180:
            preview = f"{preview[:177]}…"
        return ft.Container(
            padding=12,
            bgcolor=palette.surface,
            border_radius=10,
            border=ft.Border.all(1, palette.border),
            on_click=lambda _event, chat_id=chat.conversation_id: on_open_chat(chat_id),
            content=ft.Row(
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
                controls=[
                    ft.Column(
                        expand=True,
                        spacing=4,
                        controls=[
                            ft.Text(
                                chat.title,
                                size=13,
                                weight=ft.FontWeight.W_600,
                                color=palette.text,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                            ft.Text(
                                preview,
                                size=11,
                                color=palette.muted_text,
                                max_lines=2,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                            ft.Text(
                                translations(
                                    "history.chat_meta",
                                    date=updated_label,
                                    count=chat.message_count,
                                ),
                                size=9,
                                color=palette.subtle_text,
                            ),
                        ],
                    ),
                    ft.IconButton(
                        icon=ft.Icons.DELETE_OUTLINE,
                        tooltip=translations("history.delete_tooltip"),
                        icon_color=palette.muted_text,
                        on_click=lambda _event, item=chat: confirm_chat_deletion(item),
                    ),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, color=palette.subtle_text),
                ],
            ),
        )

    def confirm_chat_deletion(chat: ChatSummary) -> None:
        def delete_chat(_event) -> None:
            chat_store.delete_chat(chat.conversation_id)
            page.pop_dialog()
            render_results(update=True)

        dialog = ft.AlertDialog(
            modal=True,
            title=translations("history.delete_title"),
            content=ft.Text(translations("history.delete_message")),
            actions=[
                ft.TextButton(
                    translations("history.delete_cancel"),
                    on_click=lambda _event: page.pop_dialog(),
                ),
                ft.TextButton(
                    translations("history.delete_confirm"),
                    on_click=delete_chat,
                ),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
        page.show_dialog(dialog)

    def render_results(*, update: bool = False) -> None:
        chats = chat_store.list_chats(search_field.value or "")
        if chats:
            results: list[ft.Control] = [build_chat_row(chat) for chat in chats]
        else:
            empty_message = (
                translations("history.no_matches")
                if (search_field.value or "").strip()
                else translations("history.empty")
            )
            results = [
                ft.Container(
                    padding=16,
                    alignment=ft.Alignment.CENTER,
                    content=ft.Text(
                        empty_message,
                        size=12,
                        color=palette.muted_text,
                        text_align=ft.TextAlign.CENTER,
                    ),
                )
            ]
        page_content.controls = [header, search_field, search_help, *results]
        if update:
            page_content.update()

    render_results()
    return ft.Container(
        expand=True,
        padding=ft.Padding(14, 12, 14, 14),
        bgcolor=palette.background,
        content=page_content,
    )
