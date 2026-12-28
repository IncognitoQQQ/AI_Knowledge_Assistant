"""Chat composer for text, file picker attachments, and desktop file drops."""

from __future__ import annotations

import asyncio
import sys
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

import flet as ft
import flet_dropzone as ftd

from ai_assistant.components.chat_attachments import (
    ALLOWED_ATTACHMENT_EXTENSIONS,
    ChatAttachment,
    build_attachment_chip,
)
from ai_assistant.components.chat_messages import ChatMessage, update_chat_transcript
from ai_assistant.services.answering.models import AssistantAnswer
from ai_assistant.i18n import Translations
from ai_assistant.services import InputKind, classify_file
from ai_assistant.services.ingestion import (
    DocumentIngestionResult,
    DocumentInput,
    IngestionStatus,
)
from ai_assistant.theme import ThemePalette


@dataclass
class ChatComposerState:
    """Draft and attachment state kept across theme redraws."""

    draft_text: str = ""
    selected_files: list[ChatAttachment] = field(default_factory=list)
    messages: list[ChatMessage] = field(default_factory=list)
    conversation_id: str | None = None
    last_ingestion_results: tuple[DocumentIngestionResult, ...] = ()
    is_busy: bool = False


def build_chat_composer(
    page: ft.Page,
    palette: ThemePalette,
    translations: Translations,
    file_picker: ft.FilePicker,
    state: ChatComposerState,
    on_ingest: Callable[
        [tuple[DocumentInput, ...]], Awaitable[tuple[DocumentIngestionResult, ...]]
    ],
    on_answer: Callable[[str], Awaitable[AssistantAnswer]],
    on_messages_changed: Callable[[ChatComposerState], None],
    transcript: ft.Column,
) -> ftd.Dropzone:
    """Build a composer that accepts typed text, picked files, and file drops."""
    attachment_list = ft.Row(
        spacing=6,
        run_spacing=6,
        wrap=True,
        controls=[],
    )
    attachment_status = ft.Text(
        value="",
        size=10,
        color=palette.subtle_text,
        visible=False,
    )
    drop_surface: ft.Container
    message_field: ft.TextField

    def render_attachments() -> None:
        attachment_list.controls = [
            build_attachment_chip(
                file, palette, translations, on_remove=remove_attachment
            )
            for file in state.selected_files
        ]
        attachment_list.visible = bool(state.selected_files)

    def remove_attachment(attachment_key: str) -> None:
        state.selected_files[:] = [
            file for file in state.selected_files if file.key != attachment_key
        ]
        render_attachments()
        page.update()

    def add_file_attachments(files: list[ft.FilePickerFile]) -> None:
        existing_keys = {file.key for file in state.selected_files}
        for file in files:
            attachment_key = file.path or f"{file.name}:{file.size}"
            if attachment_key not in existing_keys:
                state.selected_files.append(
                    ChatAttachment(
                        key=attachment_key,
                        name=file.name,
                        path=file.path,
                        size=file.size,
                    )
                )
                existing_keys.add(attachment_key)

    async def choose_attachments(_event) -> None:
        try:
            files = await file_picker.pick_files(
                dialog_title=translations("chat.pick_title"),
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=ALLOWED_ATTACHMENT_EXTENSIONS,
                allow_multiple=True,
                with_data=False,
            )
        except Exception as error:
            attachment_status.value = (
                translations("chat.pick_error")
            )
            attachment_status.visible = True
            print(
                f"[chat-input] file_picker_error={error}",
                file=sys.stderr,
                flush=True,
            )
            page.update()
            return

        add_file_attachments(files)
        attachment_status.visible = False
        render_attachments()
        page.update()

    def add_dropped_files(event: ftd.DropzoneEvent) -> None:
        existing_keys = {file.key for file in state.selected_files}
        rejected_names: list[str] = []

        for dropped_file in event.files:
            classified_file = classify_file(
                dropped_file.name,
                file_path=dropped_file.path,
            )
            if classified_file.kind is InputKind.OTHER:
                rejected_names.append(dropped_file.name)
                continue

            attachment_key = dropped_file.path or dropped_file.name
            if attachment_key in existing_keys:
                continue

            state.selected_files.append(
                ChatAttachment(
                    key=attachment_key,
                    name=dropped_file.name,
                    path=dropped_file.path,
                )
            )
            existing_keys.add(attachment_key)

        attachment_status.value = (
            translations("chat.unsupported", files=", ".join(rejected_names[:2]))
            if rejected_names
            else ""
        )
        attachment_status.visible = bool(rejected_names)
        reset_drop_surface()
        render_attachments()
        page.update()

    def highlight_drop_surface(_event) -> None:
        drop_surface.border = ft.Border.all(2, palette.accent)
        drop_surface.bgcolor = palette.accent_surface
        page.update()

    def reset_drop_surface(_event=None) -> None:
        drop_surface.border = ft.Border.all(1, palette.border)
        drop_surface.bgcolor = palette.background

    def render_messages() -> None:
        update_chat_transcript(transcript, palette, state.messages, translations)

    async def scroll_to_latest_message() -> None:
        page.update()
        try:
            # Flet applies the control update before the client finishes laying
            # out the new bubbles. Wait for that frame, then jump to the true
            # end; repeat once so wrapped answer text is included in the extent.
            await asyncio.sleep(0.05)
            await transcript.scroll_to(offset=-1, duration=0)
            await asyncio.sleep(0.05)
            await transcript.scroll_to(offset=-1, duration=0)
        except RuntimeError:
            # The transcript can be detached while the application is closing.
            return

    async def submit_input(_event=None) -> None:
        if state.is_busy:
            return
        question = (message_field.value or "").strip()
        state.draft_text = question
        document_files = [
            file
            for file in state.selected_files
            if classify_file(file.name).kind is InputKind.DOCUMENT
        ]
        unsupported_files = [
            file
            for file in state.selected_files
            if classify_file(file.name).kind is not InputKind.DOCUMENT
        ]
        if not question and not document_files:
            if state.selected_files:
                attachment_status.value = translations("chat.documents_only")
                attachment_status.color = ft.Colors.RED_400
                attachment_status.visible = True
            else:
                attachment_status.value = translations("chat.ask_or_attach")
                attachment_status.color = palette.muted_text
                attachment_status.visible = True
            page.update()
            return

        state.is_busy = True
        send_button.disabled = True
        if question:
            state.messages.append(ChatMessage(role="user", text=question))
            on_messages_changed(state)
            state.draft_text = ""
            message_field.value = ""
            render_messages()
        if document_files:
            attachment_status.value = translations("chat.indexing")
        elif question:
            attachment_status.value = translations("chat.answering")
        attachment_status.color = palette.muted_text
        attachment_status.visible = True
        page.update()
        if question:
            await scroll_to_latest_message()

        scroll_after_response = False
        try:
            ingestion_summary = ""
            ingestion_error: Exception | None = None
            if document_files:
                documents = tuple(
                    DocumentInput(file_name=file.name, file_path=file.path or "")
                    for file in document_files
                )
                try:
                    results = await on_ingest(documents)
                    state.last_ingestion_results = results
                    ingestion_summary = _summarize_ingestion(results, translations)
                    successful_paths = {
                        result.file_path
                        for result in results
                        if result.status
                        in {IngestionStatus.COMPLETE, IngestionStatus.DUPLICATE}
                    }
                    state.selected_files[:] = [
                        file
                        for file in state.selected_files
                        if file.path not in successful_paths
                    ]
                except Exception as error:
                    ingestion_error = error

            if question:
                attachment_status.value = translations("chat.answering")
                page.update()
                try:
                    answer = await on_answer(question)
                    state.messages.append(
                        ChatMessage(
                            role="assistant",
                            text=answer.text,
                            sources=answer.sources,
                        )
                    )
                    on_messages_changed(state)
                    render_messages()
                    scroll_after_response = True
                except Exception as error:
                    state.messages.append(
                        ChatMessage(
                            role="assistant",
                            text=translations("chat.answer_error", error=error),
                        )
                    )
                    on_messages_changed(state)
                    render_messages()
                    scroll_after_response = True
                    attachment_status.color = ft.Colors.RED_400
                    attachment_status.value = translations("chat.search_error", error=error)
                else:
                    attachment_status.color = palette.accent
                    attachment_status.value = translations("chat.answer_ready")

            if ingestion_error is not None:
                attachment_status.color = ft.Colors.RED_400
                attachment_status.value = (
                    translations("chat.ingest_error", error=ingestion_error)
                )
            elif ingestion_summary and not question:
                attachment_status.color = (
                    ft.Colors.RED_400
                    if translations("chat.errors", count=0).split(":", 1)[0] + ":"
                    in ingestion_summary
                    else palette.accent
                )
                attachment_status.value = ingestion_summary

            if unsupported_files:
                attachment_status.value += (
                    translations("chat.image_count", count=len(unsupported_files))
                )
        finally:
            state.is_busy = False
            send_button.disabled = False
            render_attachments()
            render_messages()
            page.update()
            if scroll_after_response:
                await scroll_to_latest_message()

    def update_draft(_event) -> None:
        state.draft_text = message_field.value or ""

    message_field = ft.TextField(
        value=state.draft_text,
        hint_text=translations("chat.input_hint"),
        border=ft.NoInputBorder(),
        bgcolor=ft.Colors.TRANSPARENT,
        color=palette.text,
        hint_style=ft.TextStyle(color=palette.subtle_text, size=13),
        text_size=13,
        min_lines=1,
        max_lines=3,
        expand=True,
        content_padding=ft.Padding(2, 8, 2, 8),
        on_submit=submit_input,
        on_change=update_draft,
    )

    send_button = ft.IconButton(
        icon=ft.Icons.ARROW_UPWARD,
        tooltip=translations("chat.send"),
        icon_color=ft.Colors.WHITE,
        bgcolor=palette.accent,
        icon_size=18,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=12)),
        on_click=submit_input,
    )

    prompt_field = ft.Container(
        padding=ft.Padding(8, 6, 8, 6),
        border_radius=17,
        bgcolor=palette.surface,
        border=ft.Border.all(1, palette.border),
        content=ft.Row(
            spacing=5,
            vertical_alignment=ft.CrossAxisAlignment.END,
            controls=[
                ft.IconButton(
                    icon=ft.Icons.ATTACH_FILE,
                    tooltip=translations("chat.attach"),
                    icon_size=19,
                    icon_color=palette.muted_text,
                    hover_color=palette.surface_alt,
                    on_click=choose_attachments,
                ),
                message_field,
                send_button,
            ],
        ),
    )

    drop_surface = ft.Container(
        padding=ft.Padding(0, 0, 0, 2),
        border_radius=18,
        border=ft.Border.all(1, palette.border),
        bgcolor=palette.background,
        content=ft.Column(
            spacing=5,
            controls=[
                attachment_list,
                prompt_field,
                attachment_status,
                ft.Text(
                    translations("chat.drop_hint"),
                    size=10,
                    color=palette.subtle_text,
                ),
            ],
        ),
    )

    render_attachments()
    return ftd.Dropzone(
        content=drop_surface,
        allowed_file_types=ALLOWED_ATTACHMENT_EXTENSIONS,
        on_dropped=add_dropped_files,
        on_entered=highlight_drop_surface,
        on_exited=reset_drop_surface,
    )


def _summarize_ingestion(
    results: tuple[DocumentIngestionResult, ...],
    translations: Translations,
) -> str:
    completed_count = sum(
        result.status is IngestionStatus.COMPLETE for result in results
    )
    duplicate_count = sum(
        result.status is IngestionStatus.DUPLICATE for result in results
    )
    failed_results = [
        result for result in results if result.status is IngestionStatus.FAILED
    ]
    summary_parts = [translations("chat.ingested", count=completed_count)]
    if duplicate_count:
        summary_parts.append(translations("chat.duplicates", count=duplicate_count))
    if failed_results:
        summary_parts.append(translations("chat.errors", count=len(failed_results)))
        if failed_results[0].error is not None:
            summary_parts.append(failed_results[0].error.message)
    return "; ".join(summary_parts) + "."
