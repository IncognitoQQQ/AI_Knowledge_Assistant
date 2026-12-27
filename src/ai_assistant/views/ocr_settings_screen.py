"""Settings page for local OCR configuration."""

from __future__ import annotations

from collections.abc import Callable

import flet as ft

from ai_assistant.i18n import Translations
from ai_assistant.components.settings import build_settings_section
from ai_assistant.services.ingestion.ocr import create_ocr_provider
from ai_assistant.services.settings import (
    AppSettings,
    OcrSettings,
    SettingsStore,
)
from ai_assistant.theme import ThemePalette


def build_ocr_settings_screen(
    palette: ThemePalette,
    *,
    settings_store: SettingsStore,
    on_back: Callable,
    translations: Translations,
) -> ft.Container:
    """Build OCR configuration controls and save handlers."""
    current_settings = settings_store.load()
    current_ocr = current_settings.ocr

    ocr_enabled_switch = ft.Switch(value=current_ocr.enabled, label=translations("ocr.enabled"))
    executable_path_field = ft.TextField(
        label=translations("ocr.executable"),
        value=current_ocr.executable_path,
        hint_text=translations("ocr.executable_hint"),
        dense=True,
    )
    language_data_path_field = ft.TextField(
        label=translations("ocr.data_path"),
        value=current_ocr.language_data_path,
        hint_text=translations("ocr.data_hint"),
        dense=True,
    )
    language_choices = ft.Row(spacing=8, wrap=True, controls=[])
    selected_language_codes = set(current_ocr.languages)
    available_languages_text = ft.Text(
        "",
        size=10,
        color=palette.subtle_text,
    )
    ocr_status = ft.Text("", size=11, color=palette.muted_text)

    def update_language_selection(event) -> None:
        language_code = event.control.data
        if event.control.value:
            selected_language_codes.add(language_code)
        else:
            selected_language_codes.discard(language_code)

    def refresh_language_models(_event=None) -> None:
        draft_ocr_settings = OcrSettings(
            provider_name=current_ocr.provider_name,
            executable_path=(executable_path_field.value or "").strip(),
            language_data_path=(language_data_path_field.value or "").strip(),
            languages=current_ocr.languages,
        )
        try:
            available_languages = create_ocr_provider(
                draft_ocr_settings
            ).available_languages()
        except RuntimeError:
            available_languages = ()
        language_choices.controls = [
            ft.Checkbox(
                label=language,
                data=language,
                value=language in selected_language_codes,
                on_change=update_language_selection,
            )
            for language in available_languages
        ]
        available_languages_text.value = (
            translations("ocr.found", count=len(available_languages))
            if available_languages
            else translations("ocr.not_found")
        )
        if _event is not None:
            language_choices.update()
            available_languages_text.update()

    refresh_language_models()

    def save_ocr_settings(_event) -> None:
        selected_languages = tuple(
            checkbox.data
            for checkbox in language_choices.controls
            if checkbox.value
        )
        if ocr_enabled_switch.value and not selected_languages:
            ocr_status.value = translations("ocr.choose_one")
            ocr_status.color = ft.Colors.RED_400
            ocr_status.update()
            return
        updated_settings = AppSettings(
            language=current_settings.language,
            ocr=OcrSettings(
                enabled=bool(ocr_enabled_switch.value),
                provider_name=current_ocr.provider_name,
                executable_path=(executable_path_field.value or "").strip(),
                language_data_path=(language_data_path_field.value or "").strip(),
                languages=selected_languages,
            )
        )
        try:
            settings_store.save(updated_settings)
            current_languages = set(updated_settings.ocr.languages)
            selected_language_codes.clear()
            selected_language_codes.update(current_languages)
            for checkbox in language_choices.controls:
                checkbox.value = checkbox.data in current_languages
            language_choices.update()
            available_languages_text.value = _available_languages_message(
                updated_settings.ocr, translations
            )
            ocr_status.value = translations("ocr.saved")
            ocr_status.color = palette.accent
        except Exception as error:
            ocr_status.value = translations("ocr.save_error", error=error)
            ocr_status.color = ft.Colors.RED_400
        page_update = getattr(ocr_status, "update", None)
        if page_update:
            page_update()
        available_languages_text.update()

    ocr_section = build_settings_section(
        "OCR",
        translations("ocr.description"),
        palette,
        [
            ft.Text(
                translations("ocr.provider", provider=current_ocr.provider_name),
                size=11,
                color=palette.muted_text,
            ),
            ocr_enabled_switch,
            executable_path_field,
            language_data_path_field,
            ft.OutlinedButton(
                translations("ocr.find"),
                icon=ft.Icons.FOLDER_OPEN_OUTLINED,
                on_click=refresh_language_models,
            ),
            ft.Text(translations("ocr.available"), size=11, color=palette.text),
            language_choices,
            available_languages_text,
            ft.FilledButton(translations("ocr.save"), icon=ft.Icons.SAVE_OUTLINED, on_click=save_ocr_settings),
            ocr_status,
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
                            tooltip=translations("settings.back"),
                            icon_color=palette.text,
                            on_click=on_back,
                        ),
                        ft.Text(
                            "OCR",
                            size=21,
                            weight=ft.FontWeight.W_700,
                            color=palette.text,
                        ),
                    ],
                ),
                ocr_section,
            ],
        ),
    )


def _available_languages_message(
    ocr_settings: OcrSettings, translations: Translations
) -> str:
    try:
        available_languages = create_ocr_provider(ocr_settings).available_languages()
    except RuntimeError:
        return translations("ocr.provider_missing", provider=ocr_settings.provider_name)
    if not available_languages:
        return translations("ocr.models_missing")
    return translations("ocr.models_found", languages=", ".join(available_languages))
