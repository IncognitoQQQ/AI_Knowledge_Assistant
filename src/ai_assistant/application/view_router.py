"""Route between desktop screens and render the active view."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import replace
import sqlite3
import sys

import flet as ft

from ai_assistant.components import ChatComposerState
from ai_assistant.i18n import Translations
from ai_assistant.services.ingestion import DocumentIngestionResult, DocumentInput
from ai_assistant.services.answering.models import AssistantAnswer
from ai_assistant.services.chat_history import ChatHistoryStore
from ai_assistant.services.settings import CredentialStore, SettingsStore
from ai_assistant.theme import get_palette
from ai_assistant.views.embedding_model_settings_screen import (
    build_embedding_model_settings_screen,
)
from ai_assistant.views.home_screen import build_home_screen
from ai_assistant.views.history_screen import build_history_screen
from ai_assistant.views.language_settings_screen import build_language_settings_screen
from ai_assistant.views.ocr_settings_screen import build_ocr_settings_screen
from ai_assistant.views.observer_settings_screen import build_observer_settings_screen
from ai_assistant.services.observability import get_observability_service
from ai_assistant.views.statistics_screen import build_statistics_screen
from ai_assistant.views.settings_screen import build_settings_screen


class ViewRouter:
    """Own screen selection, theme state, and screen construction."""

    def __init__(
        self,
        page: ft.Page,
        *,
        file_picker: ft.FilePicker,
        composer_state: ChatComposerState,
        settings_store: SettingsStore,
        credential_store: CredentialStore,
        chat_history_store: ChatHistoryStore,
        on_ingest: Callable[
            [tuple[DocumentInput, ...]],
            Awaitable[tuple[DocumentIngestionResult, ...]],
        ],
        on_answer: Callable[[str], Awaitable[AssistantAnswer]],
    ) -> None:
        self._page = page
        self._file_picker = file_picker
        self._composer_state = composer_state
        self._settings_store = settings_store
        self._credential_store = credential_store
        self._chat_history_store = chat_history_store
        self._on_ingest = on_ingest
        self._on_answer = on_answer
        self._is_dark = True
        self._active_view = "home"
        self._language = self._settings_store.load().language
        self._translations = Translations(self._language)

    def render(self) -> None:
        """Rebuild the current screen with the selected theme."""
        palette = get_palette(self._is_dark)
        self._page.controls.clear()
        if self._active_view == "settings":
            screen = build_settings_screen(
                palette,
                on_back=self.show_home,
                on_open_ocr=self.show_ocr_settings,
                on_open_embedding_model=self.show_embedding_model_settings,
                on_open_language=self.show_language_settings,
                on_open_observer=self.show_observer_settings,
                on_open_statistics=self.show_statistics,
                translations=self._translations,
            )
        elif self._active_view == "history":
            screen = build_history_screen(
                palette,
                page=self._page,
                chat_store=self._chat_history_store,
                translations=self._translations,
                on_back=self.show_home,
                on_new_chat=self.start_new_chat,
                on_open_chat=self.open_chat,
            )
        elif self._active_view == "language_settings":
            screen = build_language_settings_screen(
                palette,
                language=self._language,
                translations=self._translations,
                on_back=self.show_settings,
                on_change_language=self.change_language,
            )
        elif self._active_view == "ocr_settings":
            screen = build_ocr_settings_screen(
                palette,
                settings_store=self._settings_store,
                on_back=self.show_settings,
                translations=self._translations,
            )
        elif self._active_view == "embedding_model_settings":
            screen = build_embedding_model_settings_screen(
                palette,
                credential_store=self._credential_store,
                on_back=self.show_settings,
                translations=self._translations,
            )
        elif self._active_view == "observer_settings":
            screen = build_observer_settings_screen(
                palette,
                settings_store=self._settings_store,
                credential_store=self._credential_store,
                on_back=self.show_settings,
                translations=self._translations,
            )
        elif self._active_view == "statistics":
            screen = build_statistics_screen(
                palette,
                metrics=get_observability_service().metrics_store.snapshot(),
                on_back=self.show_settings,
                on_refresh=lambda _event: self._show("statistics"),
            )
        else:
            screen = build_home_screen(
                self._page,
                palette,
                translations=self._translations,
                is_dark=self._is_dark,
                on_toggle_theme=self.toggle_theme,
                on_open_settings=self.show_settings,
                on_open_history=self.show_history,
                file_picker=self._file_picker,
                composer_state=self._composer_state,
                on_ingest=self._on_ingest,
                on_answer=self._on_answer,
                on_messages_changed=self.save_current_chat,
            )
        self._page.add(screen)

    def show_home(self, _event=None) -> None:
        self._show("home")

    def show_settings(self, _event=None) -> None:
        self._show("settings")

    def show_history(self, _event=None) -> None:
        self._show("history")

    def open_chat(self, conversation_id: str) -> None:
        self._composer_state.conversation_id = conversation_id
        self._composer_state.messages = self._chat_history_store.load_messages(
            conversation_id
        )
        self._composer_state.draft_text = ""
        self._composer_state.selected_files.clear()
        self._composer_state.last_ingestion_results = ()
        self._show("home")

    def start_new_chat(self, _event=None) -> None:
        self._composer_state.conversation_id = None
        self._composer_state.messages.clear()
        self._composer_state.draft_text = ""
        self._composer_state.selected_files.clear()
        self._composer_state.last_ingestion_results = ()
        self._show("home")

    def save_current_chat(self, state: ChatComposerState) -> None:
        """Persist transcript changes without exposing chat text to a model."""
        try:
            state.conversation_id = self._chat_history_store.save_messages(
                state.conversation_id, state.messages
            )
        except (OSError, sqlite3.Error) as error:
            print(f"[chat-history] save_failed={error}", file=sys.stderr, flush=True)

    def show_ocr_settings(self, _event=None) -> None:
        self._show("ocr_settings")

    def show_embedding_model_settings(self, _event=None) -> None:
        self._show("embedding_model_settings")

    def show_language_settings(self, _event=None) -> None:
        self._show("language_settings")

    def show_observer_settings(self, _event=None) -> None:
        self._show("observer_settings")

    def show_statistics(self, _event=None) -> None:
        self._show("statistics")

    def toggle_theme(self, _event=None) -> None:
        self._is_dark = not self._is_dark
        self._page.theme_mode = ft.ThemeMode.DARK if self._is_dark else ft.ThemeMode.LIGHT
        self._page.bgcolor = get_palette(self._is_dark).background
        self.render()

    def change_language(self, event) -> None:
        language = event.control.value
        if language not in {"ua", "us"} or language == self._language:
            return
        settings = self._settings_store.load()
        self._settings_store.save(replace(settings, language=language))
        self._language = language
        self._translations = Translations(language)
        self._page.title = self._translations("app.title")
        self.render()

    def _show(self, view_name: str) -> None:
        self._active_view = view_name
        self.render()
