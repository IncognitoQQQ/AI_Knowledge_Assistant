"""Settings page for the OpenAI embeddings credential."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from ai_assistant.components.settings import build_settings_section
from ai_assistant.services.settings import CredentialStore
from ai_assistant.theme import ThemePalette


def build_embedding_model_settings_screen(
    palette: ThemePalette,
    *,
    credential_store: CredentialStore,
    on_back: Callable,
) -> ft.Container:
    """Build the OpenAI key form without exposing a saved secret."""
    key_is_configured = False
    key_status_message = "Ключ ще не збережено."
    try:
        key_is_configured = bool(credential_store.read("openai_api_key"))
        if key_is_configured:
            key_status_message = "Ключ збережено у Windows Credential Manager."
    except Exception as error:
        key_status_message = str(error)

    api_key_field = ft.TextField(
        label="OpenAI API key",
        value="",
        password=True,
        can_reveal_password=False,
        hint_text="sk-•••••••• збережений" if key_is_configured else "sk-…",
        dense=True,
    )
    key_status = ft.Text(key_status_message, size=11, color=palette.muted_text)

    def save_api_key(_event) -> None:
        api_key = (api_key_field.value or "").strip()
        if not api_key:
            key_status.value = "Введіть API key перед збереженням."
            key_status.color = ft.Colors.RED_400
            key_status.update()
            return
        try:
            credential_store.save("openai_api_key", api_key)
            api_key_field.value = ""
            api_key_field.hint_text = "sk-•••••••• збережений"
            key_status.value = "Ключ збережено у Windows Credential Manager."
            key_status.color = palette.accent
        except Exception as error:
            key_status.value = f"Не вдалося зберегти ключ: {error}"
            key_status.color = ft.Colors.RED_400
        api_key_field.update()
        key_status.update()

    embedding_section = build_settings_section(
        "Embedding Model",
        "Вектори документів створюються через OpenAI text-embedding-3-small.",
        palette,
        [
            api_key_field,
            ft.FilledButton(
                "Зберегти ключ",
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
                            tooltip="До налаштувань",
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
