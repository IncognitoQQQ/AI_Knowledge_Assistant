"""Route between desktop screens and render the active view."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

import flet as ft

from ai_assistant.components import ChatComposerState
from ai_assistant.services.ingestion import DocumentIngestionResult, DocumentInput
from ai_assistant.services.answering.models import AssistantAnswer
from ai_assistant.services.settings import CredentialStore, SettingsStore
from ai_assistant.theme import get_palette
from ai_assistant.views.embedding_model_settings_screen import (
    build_embedding_model_settings_screen,
)
from ai_assistant.views.home_screen import build_home_screen
from ai_assistant.views.ocr_settings_screen import build_ocr_settings_screen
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
        self._on_ingest = on_ingest
        self._on_answer = on_answer
        self._is_dark = True
        self._active_view = "home"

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
            )
        elif self._active_view == "ocr_settings":
            screen = build_ocr_settings_screen(
                palette,
                settings_store=self._settings_store,
                on_back=self.show_settings,
            )
        elif self._active_view == "embedding_model_settings":
            screen = build_embedding_model_settings_screen(
                palette,
                credential_store=self._credential_store,
                on_back=self.show_settings,
            )
        else:
            screen = build_home_screen(
                self._page,
                palette,
                is_dark=self._is_dark,
                on_toggle_theme=self.toggle_theme,
                on_open_settings=self.show_settings,
                file_picker=self._file_picker,
                composer_state=self._composer_state,
                on_ingest=self._on_ingest,
                on_answer=self._on_answer,
            )
        self._page.add(screen)

    def show_home(self, _event=None) -> None:
        self._show("home")

    def show_settings(self, _event=None) -> None:
        self._show("settings")

    def show_ocr_settings(self, _event=None) -> None:
        self._show("ocr_settings")

    def show_embedding_model_settings(self, _event=None) -> None:
        self._show("embedding_model_settings")

    def toggle_theme(self, _event=None) -> None:
        self._is_dark = not self._is_dark
        self._page.theme_mode = ft.ThemeMode.DARK if self._is_dark else ft.ThemeMode.LIGHT
        self._page.bgcolor = get_palette(self._is_dark).background
        self.render()

    def _show(self, view_name: str) -> None:
        self._active_view = view_name
        self.render()
