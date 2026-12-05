"""Searchable, filterable bilti register."""

import asyncio
from typing import Any, Callable

import flet as ft

from services import bilti_service
from strings_ur import (
    CLOSE,
    LIST_ALL,
    LIST_APPLY_FILTERS,
    LIST_CLEAR_FILTERS,
    LIST_DATE_FROM,
    LIST_DATE_TO,
    LIST_EMPTY,
    LIST_FILTER,
    LIST_FILTER_BROKER,
    LIST_FILTER_INVALID,
    LIST_FILTER_STATUS,
    LIST_FILTER_TITLE,
    LIST_FILTER_VEHICLE,
    LIST_NEW_BILTI,
    LIST_NEXT,
    LIST_PAGE,
    LIST_PREVIOUS,
    LIST_ROUTE_ARROW,
    LIST_SEARCH_HINT,
    LIST_TITLE,
    STATUS_CLEAR,
    STATUS_GARI_BAQI,
    STATUS_PARTY_BAQI,
)
from ui.format import format_date, format_money, parse_date
from ui.theme import card, section_title, status_chip

PAGE_SIZE = 50
_STATUSES = (
    ("Clear", STATUS_CLEAR),
    ("Gari baqi", STATUS_GARI_BAQI),
    ("Party baqi", STATUS_PARTY_BAQI),
)


def build_list_screen(
    page: ft.Page,
    con: Any,
    on_open: Callable[[int], None],
    on_new: Callable[[], None],
) -> ft.Control:
    filters: dict[str, Any] = {}
    offset = 0
    has_next = False
    pending_search: asyncio.Task[None] | None = None

    results = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO, expand=True)
    page_label = ft.Text()
    previous_button = ft.OutlinedButton(
        content=LIST_PREVIOUS, height=48, disabled=True
    )
    next_button = ft.OutlinedButton(content=LIST_NEXT, height=48, disabled=True)

    def show_message(message: str) -> None:
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(LIST_TITLE),
                content=ft.Text(message),
                actions=[
                    ft.TextButton(
                        content=CLOSE,
                        on_click=lambda _: page.pop_dialog(),
                    )
                ],
            )
        )

    def render(rows: list[dict]) -> None:
        controls: list[ft.Control] = []
        for row in rows:
            route = (
                f"{row.get('from_stop') or ''} {LIST_ROUTE_ARROW} "
                f"{row.get('to_stop') or ''}"
            ).strip()
            controls.append(
                ft.Container(
                    content=card(
                        ft.Column(
                            controls=[
                                ft.Row(
                                    controls=[
                                        ft.Text(
                                            f"{row['bilti_no']}",
                                            size=18,
                                            weight=ft.FontWeight.BOLD,
                                            rtl=False,
                                        ),
                                        ft.Text(
                                            format_date(row["date"]),
                                            rtl=False,
                                        ),
                                    ],
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                ),
                                ft.Text(row.get("vehicle_no") or ""),
                                ft.Text(route),
                                ft.Row(
                                    controls=[
                                        ft.Text(
                                            format_money(row["kiraya"]),
                                            size=17,
                                            weight=ft.FontWeight.W_600,
                                            rtl=False,
                                        ),
                                        status_chip(row["status"]),
                                    ],
                                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                ),
                            ],
                            spacing=8,
                        )
                    ),
                    on_click=lambda _, bilti_id=row["id"]: on_open(bilti_id),
                    ink=True,
                )
            )
        if not controls:
            controls.append(
                card(ft.Column(
                    controls=[
                        ft.Text(LIST_EMPTY),
                        ft.FilledButton(
                            content=LIST_NEW_BILTI,
                            icon=ft.Icons.ADD,
                            on_click=lambda _: on_new(),
                            height=48,
                        ),
                    ],
                    spacing=8,
                ))
            )
        results.controls = controls
        page_label.value = f"{LIST_PAGE} {offset // PAGE_SIZE + 1}"
        previous_button.disabled = offset == 0
        next_button.disabled = not has_next
        page.update()

    def load(reset: bool = True) -> None:
        nonlocal offset, has_next
        if reset:
            offset = 0
        rows = bilti_service.search(
            con,
            text=search_bar.value or None,
            limit=PAGE_SIZE,
            offset=offset,
            **filters,
        )
        has_next = len(rows) == PAGE_SIZE
        render(rows)

    async def debounced_search(_: ft.ControlEvent) -> None:
        nonlocal pending_search
        if pending_search is not None and not pending_search.done():
            pending_search.cancel()

        async def run_after_delay() -> None:
            await asyncio.sleep(0.35)
            load()

        pending_search = asyncio.create_task(run_after_delay())

    def submit_search(_: ft.ControlEvent) -> None:
        nonlocal pending_search
        if pending_search is not None and not pending_search.done():
            pending_search.cancel()
        load()

    search_bar = ft.SearchBar(
        bar_hint_text=LIST_SEARCH_HINT,
        bar_leading=ft.Icon(ft.Icons.SEARCH),
        bar_trailing=[
            ft.IconButton(
                icon=ft.Icons.FILTER_LIST,
                tooltip=LIST_FILTER,
                width=48,
                height=48,
                on_click=lambda _: open_filters(),
            )
        ],
        on_change=debounced_search,
        on_submit=submit_search,
        height=56,
        expand=True,
    )

    def open_filters() -> None:
        brokers = bilti_service.list_brokers(con)
        from_date = ft.TextField(
            label=LIST_DATE_FROM,
            hint_text="DD.MM.YY",
            value=format_date(filters["date_from"]) if filters.get("date_from") else "",
        )
        to_date = ft.TextField(
            label=LIST_DATE_TO,
            hint_text="DD.MM.YY",
            value=format_date(filters["date_to"]) if filters.get("date_to") else "",
        )
        broker = ft.Dropdown(
            label=LIST_FILTER_BROKER,
            value=str(filters.get("broker_id") or ""),
            options=[
                ft.DropdownOption(key="", text=LIST_ALL),
                *[
                    ft.DropdownOption(key=str(item["id"]), text=item["name"])
                    for item in brokers
                ],
            ],
            height=56,
        )
        status = ft.Dropdown(
            label=LIST_FILTER_STATUS,
            value=filters.get("status") or "",
            options=[
                ft.DropdownOption(key="", text=LIST_ALL),
                *[
                    ft.DropdownOption(key=code, text=label)
                    for code, label in _STATUSES
                ],
            ],
            height=56,
        )
        vehicle = ft.Dropdown(
            label=LIST_FILTER_VEHICLE,
            value=filters.get("vehicle") or "",
            options=[
                ft.DropdownOption(key="", text=LIST_ALL),
                *[
                    ft.DropdownOption(key=value, text=value)
                    for value in bilti_service.suggestions(con, "vehicle_no")
                ],
            ],
            editable=True,
            enable_filter=True,
            height=56,
        )

        def apply_filters(_: ft.ControlEvent) -> None:
            try:
                date_from = parse_date(from_date.value) if from_date.value else None
                date_to = parse_date(to_date.value) if to_date.value else None
            except ValueError:
                show_message(LIST_FILTER_INVALID)
                return
            if date_from and date_to and date_from > date_to:
                show_message(LIST_FILTER_INVALID)
                return
            filters.clear()
            if date_from:
                filters["date_from"] = date_from
            if date_to:
                filters["date_to"] = date_to
            if broker.value:
                filters["broker_id"] = int(broker.value)
            if status.value:
                filters["status"] = status.value
            if vehicle.value:
                filters["vehicle"] = vehicle.value
            page.pop_dialog()
            load()

        def clear_filters(_: ft.ControlEvent) -> None:
            filters.clear()
            page.pop_dialog()
            load()

        page.show_dialog(
            ft.BottomSheet(
                show_drag_handle=True,
                use_safe_area=True,
                content=ft.Container(
                    padding=16,
                    content=ft.Column(
                        controls=[
                            section_title(LIST_FILTER_TITLE),
                            from_date,
                            to_date,
                            broker,
                            status,
                            vehicle,
                            ft.Row(
                                controls=[
                                    ft.TextButton(
                                        content=LIST_CLEAR_FILTERS,
                                        on_click=clear_filters,
                                        height=48,
                                    ),
                                    ft.FilledButton(
                                        content=LIST_APPLY_FILTERS,
                                        on_click=apply_filters,
                                        height=48,
                                    ),
                                ],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            ),
                        ],
                        spacing=12,
                        scroll=ft.ScrollMode.AUTO,
                        tight=True,
                    ),
                ),
            )
        )

    def previous_page(_: ft.ControlEvent) -> None:
        nonlocal offset
        offset = max(0, offset - PAGE_SIZE)
        load(reset=False)

    def next_page(_: ft.ControlEvent) -> None:
        nonlocal offset
        if has_next:
            offset += PAGE_SIZE
            load(reset=False)

    previous_button.on_click = previous_page
    next_button.on_click = next_page

    load()
    return ft.Column(
        controls=[
            section_title(LIST_TITLE),
            search_bar,
            results,
            ft.Row(
                controls=[previous_button, page_label, next_button],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
            ft.FloatingActionButton(
                content=LIST_NEW_BILTI,
                icon=ft.Icons.ADD,
                on_click=lambda _: on_new(),
                height=56,
            ),
        ],
        spacing=12,
        expand=True,
    )
