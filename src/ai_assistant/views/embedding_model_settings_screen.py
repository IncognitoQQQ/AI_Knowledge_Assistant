"""Settings page for the OpenAI embeddings credential."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from ai_assistant.i18n import Translations
from ai_assistant.components.settings import build_settings_section
from ai_assistant.services.settings import CredentialStore
from ai_assistant.theme import ThemePalette


def build_embedding_model_settings_screen(
    palette: ThemePalette,
    *,
    credential_store: CredentialStore,
    on_back: Callable,
    translations: Translations,
) -> ft.Container:
    """Build the OpenAI key form without exposing a saved secret."""
    key_is_configured = False
    key_status_message = translations("embedding.key_missing")
    try:
        key_is_configured = bool(credential_store.read("openai_api_key"))
        if key_is_configured:
            key_status_message = translations("embedding.key_saved_windows")
    except Exception as error:
        key_status_message = str(error)

    api_key_field = ft.TextField(
        label=translations("embedding.key_label"),
        value="",
        password=True,
        can_reveal_password=False,
        hint_text=translations("embedding.key_hint_saved") if key_is_configured else translations("embedding.key_hint"),
        dense=True,
    )
    key_status = ft.Text(key_status_message, size=11, color=palette.muted_text)

    def save_api_key(_event) -> None:
        api_key = (api_key_field.value or "").strip()
        if not api_key:
            key_status.value = translations("embedding.key_required")
            key_status.color = ft.Colors.RED_400
            key_status.update()
            return
        try:
            credential_store.save("openai_api_key", api_key)
            api_key_field.value = ""
            api_key_field.hint_text = translations("embedding.key_hint_saved")
            key_status.value = translations("embedding.key_saved_windows")
            key_status.color = palette.accent
        except Exception as error:
            key_status.value = translations("embedding.key_save_error", error=error)
            key_status.color = ft.Colors.RED_400
        api_key_field.update()
        key_status.update()

    embedding_section = build_settings_section(
        translations("embedding.title"),
        translations("embedding.description"),
        palette,
        [
            api_key_field,
            ft.FilledButton(
                translations("embedding.save_key"),
                icon=ft.Icons.LOCK_OUTLINE,
                on_click=save_api_key,
            ),
            key_status,
        ],
    )

    return ft.Container(
        expand=True,
        padding=ft.Padding(18, 14, 18, 16),
        bgcolor=palette.background,
        content=ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=14,
            controls=[
                ft.Row(
                    spacing=8,
                    controls=[
                        ft.IconButton(
                            icon=ft.Icons.ARROW_BACK,
                            tooltip=translations("settings.back_settings"),
                            icon_color=palette.text,
                            on_click=on_back,
                        ),
                        ft.Text(
                            "Embedding Model",
                            size=21,
                            weight=ft.FontWeight.W_700,
                            color=palette.text,
                        ),
                    ],
                ),
                embedding_section,
            ],
        ),
    )
