"""Configure Opik tracing without storing API keys in the settings file."""

from __future__ import annotations

from dataclasses import replace

import flet as ft

from ai_assistant.services.observability import configure_opik
from ai_assistant.services.settings import CredentialStore, SettingsStore
from ai_assistant.i18n import Translations
from ai_assistant.theme import ThemePalette


def build_observer_settings_screen(
    palette: ThemePalette,
    *,
    settings_store: SettingsStore,
    credential_store: CredentialStore,
    translations: Translations,
    on_back,
) -> ft.Container:
    """Build the Opik settings form and persist credentials securely."""
    current = settings_store.load().observer
    key_is_saved = bool(credential_store.read("opik_api_key"))
    enabled = ft.Switch(label=translations("observer.enable"), value=current.enabled)
    api_key = ft.TextField(
        label="Opik API key",
        password=True,
        can_reveal_password=True,
        hint_text=translations("observer.api_key.hint"),
    )
    url = ft.TextField(
        label="Server URL (optional)",
        value=current.url_override,
        hint_text="For self-hosted: http://localhost:5173/api",
    )
    workspace = ft.TextField(label="Workspace", value=current.workspace)
    project = ft.TextField(
        label="Project name",
        value=current.project_name,
    )
    credential_status = ft.Text(
        translations("observer.api_key.saved")
        if key_is_saved
        else translations("observer.api_key.hint"),
        size=11,
        color=palette.muted_text,
    )

    def save_settings(_event) -> None:
        if api_key.value and api_key.value.strip():
            credential_store.save("opik_api_key", api_key.value.strip())
        observer_settings = current.__class__(
            enabled=bool(enabled.value),
            url_override=(url.value or "").strip(),
            workspace=(workspace.value or "").strip(),
            project_name=(project.value or "").strip() or "AI Knowledge Assistant",
        )
        settings_store.save(replace(settings_store.load(), observer=observer_settings))
        configure_opik(
            enabled=observer_settings.enabled,
            api_key=credential_store.read("opik_api_key"),
            url_override=observer_settings.url_override,
            workspace=observer_settings.workspace,
            project_name=observer_settings.project_name,
        )
        credential_status.value = (
            translations("observer.api_key.saved")
            if credential_store.read("opik_api_key")
            else translations("observer.api_key.not_saved")
        )
        api_key.value = ""
        credential_status.update()
        event_page = getattr(_event, "page", None)
        if event_page is not None:
            event_page.update()

    def remove_key(_event) -> None:
        credential_store.delete("opik_api_key")
        credential_status.value = translations("observer.api_key.deleted")
        credential_status.update()

    return ft.Container(
        expand=True,
        padding=ft.Padding(18, 14, 18, 16),
        bgcolor=palette.background,
        content=ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            spacing=12,
            controls=[
                ft.Row(
                    controls=[
                        ft.IconButton(icon=ft.Icons.ARROW_BACK, on_click=on_back),
                        ft.Text(translations("observer.title"), size=21, weight=ft.FontWeight.W_700, color=palette.text),
                    ]
                ),
                ft.Text(
                    translations("observer.description"),
                    size=12,
                    color=palette.muted_text,
                ),
                enabled,
                api_key,
                credential_status,
                url,
                workspace,
                project,
                ft.Row(
                    controls=[
                        ft.FilledButton("Save", icon=ft.Icons.SAVE_OUTLINED, on_click=save_settings),
                        ft.OutlinedButton("Remove saved key", on_click=remove_key),
                    ]
                ),
            ],
        ),
    )
