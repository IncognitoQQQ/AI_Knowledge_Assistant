"""Responsive local observability metrics dashboard."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime

import flet as ft
import flet_charts as fch

from ai_assistant.theme import ThemePalette

def build_statistics_screen(
    palette: ThemePalette,
    *,
    metrics: Mapping[str, object],
    on_back: Callable,
    on_refresh: Callable,
) -> ft.Container:
    """Show metric cards, charts, and the latest bounded operation history."""
    operations = tuple(metrics.get("operations", ()))
    recent_events = tuple(metrics.get("recent_events", ()))[:50]

    chart_groups = [
        fch.BarChartGroup(
            x=index,
            rods=[
                fch.BarChartRod(
                    from_y=0,
                    to_y=max(0.0, float(operation["count"])),
                    width=22,
                    color=palette.accent,
                    border_radius=4,
                    label=str(operation["count"]),
                    show_tooltip=False,
                )
            ],
        )
        for index, operation in enumerate(operations[:8])
    ]
    chart_labels = [
        fch.ChartAxisLabel(
            value=index,
            label=ft.Container(
                ft.Text(
                    _short_operation_name(str(operation["name"])),
                    size=8,
                    max_lines=1,
                    overflow=ft.TextOverflow.CLIP,
                    text_align=ft.TextAlign.CENTER,
                ),
                width=44,
                padding=2,
            ),
        )
        for index, operation in enumerate(operations[:8])
    ]
    chart = fch.BarChart(
        groups=chart_groups,
        bottom_axis=fch.ChartAxis(labels=chart_labels, label_size=25),
        left_axis=fch.ChartAxis(show_labels=False),
        max_y=max(1, max((int(item["count"]) for item in operations), default=0) + 1),
        interactive=False,
        expand=True,
    )

    metric_cards = [
        ft.Container(
            col={"xs": 6, "sm": 3},
            padding=12,
            bgcolor=palette.surface,
            border_radius=10,
            content=ft.Column(
                spacing=4,
                controls=[
                    ft.Text(label, size=10, color=palette.muted_text),
                    ft.Text(
                        str(value),
                        size=18,
                        weight=ft.FontWeight.W_700,
                        color=palette.text,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                ],
            ),
        )
        for label, value in _metric_values(metrics)
    ]

    operation_cards = [
        ft.Container(
            padding=ft.Padding(12, 8, 12, 8),
            bgcolor=palette.surface,
            border_radius=8,
            content=ft.Column(
                spacing=4,
                controls=[
                    ft.Row(
                        controls=[
                            ft.Text(
                                str(operation["name"]),
                                size=11,
                                color=palette.text,
                                expand=True,
                                max_lines=2,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                            ft.Text(
                                f"{operation['count']} разів",
                                size=10,
                                color=palette.muted_text,
                            ),
                        ]
                    ),
                    ft.Text(
                        f"Середня тривалість: {operation['average_duration_ms']} ms",
                        size=10,
                        color=palette.muted_text,
                    ),
                ],
            ),
        )
        for operation in operations
    ]

    page_content = ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=10,
    )

    static_controls = [
        ft.Row(
            controls=[
                ft.IconButton(icon=ft.Icons.ARROW_BACK, on_click=on_back),
                ft.Text(
                    "Статистика",
                    size=21,
                    weight=ft.FontWeight.W_700,
                    color=palette.text,
                    expand=True,
                ),
                ft.IconButton(
                    icon=ft.Icons.REFRESH,
                    tooltip="Оновити",
                    on_click=on_refresh,
                ),
            ]
        ),
        ft.ResponsiveRow(spacing=8, run_spacing=8, controls=metric_cards),
        ft.Text(
            "Кількість операцій за типом",
            size=14,
            weight=ft.FontWeight.W_600,
            color=palette.text,
        ),
        ft.Container(
            height=200,
            padding=ft.Padding(8, 8, 8, 4),
            bgcolor=palette.surface,
            border_radius=10,
            content=(
                chart
                if chart_groups
                else ft.Text(
                    "Поки немає метрик для графіка",
                    color=palette.muted_text,
                )
            ),
        ),
        ft.Text(
            "Операції та середня тривалість",
            size=14,
            weight=ft.FontWeight.W_600,
            color=palette.text,
        ),
        *(operation_cards or [
            ft.Text("Поки немає операцій", size=11, color=palette.muted_text)
        ]),
        ft.Text(
            "Останні дії",
            size=14,
            weight=ft.FontWeight.W_600,
            color=palette.text,
        ),
    ]

    action_rows = [
        _build_action_card(event, palette)
        for event in recent_events
    ]
    page_content.controls = [
        *static_controls,
        ft.Text(
            f"Останні дії · {len(recent_events)} збережених",
            size=10,
            color=palette.muted_text,
        ),
        *action_rows,
    ]

    return ft.Container(
        expand=True,
        padding=ft.Padding(14, 12, 14, 14),
        bgcolor=palette.background,
        content=page_content,
    )


def _metric_values(metrics: Mapping[str, object]) -> tuple[tuple[str, object], ...]:
    return (
        ("Подій (до 50)", metrics.get("total_events", 0)),
        ("Помилок", metrics.get("failed_events", 0)),
        ("Сер. тривалість", f"{metrics.get('average_duration_ms', 0)} ms"),
        ("Оброблено документів", metrics.get("documents_processed", 0)),
        ("Створено фрагментів", metrics.get("chunks_processed", 0)),
        ("Кандидатів retrieval", metrics.get("retrieved_candidates", 0)),
        ("Результатів retrieval", metrics.get("retrieved_results", 0)),
        ("Сер. top similarity", metrics.get("average_top_similarity", 0)),
    )


def _short_operation_name(operation_name: str) -> str:
    short_names = {
        "generation.answer": "Answer",
        "generation.llm_request": "LLM",
        "knowledge_query.answer": "Query",
        "retrieval.query": "Retrieval",
        "retrieval.query_embedding": "Embedding",
        "retrieval.rerank": "Rerank",
        "retrieval.vector_search": "Search",
        "ingestion.batch": "Batch",
        "ingestion.document": "Document",
    }
    return short_names.get(operation_name, operation_name.rsplit(".", 1)[-1][:10])


def _build_action_card(event: Mapping[str, object], palette: ThemePalette) -> ft.Text:
    try:
        occurred_at = datetime.fromisoformat(str(event["occurred_at"])).astimezone()
        time_label = occurred_at.strftime("%b %d, %H:%M:%S")
    except (KeyError, ValueError):
        time_label = str(event.get("occurred_at", ""))
    return ft.Text(
        f"{time_label}  ·  {event.get('operation', 'unknown')}  ·  "
        f"{event.get('status', 'unknown')}  ·  {event.get('duration_ms', 0)} ms",
        size=11,
        color=palette.text,
    )
