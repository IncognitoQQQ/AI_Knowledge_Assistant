"""Compose and run the Flet desktop application."""

from __future__ import annotations

import asyncio

import flet as ft

from ai_assistant.application.runtime import ApplicationRuntime
from ai_assistant.application.view_router import ViewRouter
from ai_assistant.components import ChatComposerState
from ai_assistant.theme import get_palette


class DesktopApplication:
    """Configure the window and connect UI screens to application services."""

    WINDOW_WIDTH = 420
    WINDOW_HEIGHT = 700
    MIN_WINDOW_WIDTH = 380
    MIN_WINDOW_HEIGHT = 620

    def __init__(self) -> None:
        self._runtime = ApplicationRuntime()
        self._is_shutting_down = False

    async def run(self, page: ft.Page) -> None:
        """Initialize the user interface and wait for database startup."""
        self._configure_page(page)
        file_picker = ft.FilePicker()
        page.services.append(file_picker)
        composer_state = ChatComposerState()
        router = ViewRouter(
            page,
            file_picker=file_picker,
            composer_state=composer_state,
            settings_store=self._runtime.settings_store,
            credential_store=self._runtime.credential_store,
            on_ingest=self._runtime.ingest,
            on_answer=self._runtime.answer,
        )
        self._show_database_startup(page)
        page.window.prevent_close = True
        page.window.on_event = self._handle_window_event(page)

        try:
            await self._runtime.wait_for_database()
        except Exception as error:
            if not self._is_shutting_down:
                self._show_database_error(page, error)
            return
        if self._is_shutting_down:
            return

        self._configure_window(page)
        router.render()

    def _configure_page(self, page: ft.Page) -> None:
        page.title = "Knowledge Assistant"
        page.padding = 0
        page.spacing = 0
        page.bgcolor = get_palette(is_dark=True).background
        page.theme_mode = ft.ThemeMode.DARK
        page.theme = ft.Theme(color_scheme_seed="#356FE5")
        page.dark_theme = ft.Theme(color_scheme_seed="#82AFFF")

    def _configure_window(self, page: ft.Page) -> None:
        page.window.width = self.WINDOW_WIDTH
        page.window.height = self.WINDOW_HEIGHT
        page.window.min_width = self.MIN_WINDOW_WIDTH
        page.window.min_height = self.MIN_WINDOW_HEIGHT
        page.window.alignment = ft.Alignment.BOTTOM_RIGHT
        page.window.resizable = True

    def _show_database_startup(self, page: ft.Page) -> None:
        page.add(
            ft.Container(
                expand=True,
                alignment=ft.Alignment.CENTER,
                content=ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.CENTER,
                    controls=[
                        ft.ProgressRing(),
                        ft.Text("Запускаємо локальну базу знань…"),
                    ],
                ),
            )
        )

    def _show_database_error(self, page: ft.Page, error: Exception) -> None:
        page.controls.clear()
        page.add(
            ft.Container(
                expand=True,
                padding=24,
                alignment=ft.Alignment.CENTER,
                content=ft.Column(
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.CENTER,
                    controls=[
                        ft.Icon(ft.Icons.ERROR_OUTLINE, color=ft.Colors.RED_400),
                        ft.Text("Не вдалося запустити локальну базу", size=18),
                        ft.Text(str(error), text_align=ft.TextAlign.CENTER),
                    ],
                ),
            )
        )

    def _handle_window_event(self, page: ft.Page):
        async def handle_window_event(event: ft.WindowEvent) -> None:
            if event.type is not ft.WindowEventType.CLOSE or self._is_shutting_down:
                return
            self._is_shutting_down = True
            await self._runtime.stop()
            page.window.prevent_close = False
            await page.window.close()

        return handle_window_event
