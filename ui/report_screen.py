"""Reports and CSV export. All report totals come from report_service."""

from datetime import date, datetime
from typing import Any

import flet as ft

from services import report_service
from strings_ur import (
    CLOSE,
    REPORT_ADDA_EARNING,
    REPORT_ADVANCE,
    REPORT_BY_BROKER,
    REPORT_BY_ROUTE,
    REPORT_BY_VEHICLE,
    REPORT_COMMISSION,
    REPORT_COUNT,
    REPORT_DAILY,
    REPORT_EXPORT_CSV,
    REPORT_EXPORT_FAILED,
    REPORT_EXPORT_SAVED,
    REPORT_INVALID_DATE,
    REPORT_KIRAYA,
    REPORT_MONTH,
    REPORT_MONTHLY,
    REPORT_MONTHLY_CHART,
    REPORT_PICK_DATE,
    REPORT_TITLE,
    REPORT_WEIGHT,
    REPORT_YEAR,
)
from ui.format import format_date, format_money, parse_date
from ui.theme import card, section_title, stat_card


def build_report_csv(month: str, totals: dict) -> str:
    return report_service.build_report_csv(month, totals)


def build_report_screen(page: ft.Page, con: Any) -> ft.Control:
    today = date.today()
    daily_date = ft.TextField(
        label=REPORT_DAILY,
        value=format_date(today.isoformat()),
        read_only=True,
        expand=True,
    )
    daily_cards = ft.Column(spacing=8)

    def show_message(message: str) -> None:
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(REPORT_TITLE),
                content=ft.Text(message),
                actions=[
                    ft.TextButton(content=CLOSE, on_click=lambda _: page.pop_dialog())
                ],
            )
        )

    def render_daily(iso_day: str) -> None:
        totals = report_service.daily(con, iso_day)
        daily_cards.controls = [
            ft.Row(
                controls=[
                    stat_card(REPORT_COUNT, str(totals["count"]), ft.Colors.GREEN_800),
                    stat_card(REPORT_KIRAYA, totals["kiraya"], ft.Colors.GREEN_800),
                ],
                spacing=8,
            ),
            ft.Row(
                controls=[
                    stat_card(REPORT_ADVANCE, totals["advance"], ft.Colors.GREEN_800),
                    stat_card(REPORT_COMMISSION, totals["commission"], ft.Colors.GREEN_800),
                ],
                spacing=8,
            ),
        ]
        page.update()

    def on_daily_change(_: ft.ControlEvent) -> None:
        if daily_picker.value:
            selected = daily_picker.value
            if isinstance(selected, datetime):
                selected = selected.astimezone().date() if selected.utcoffset() else selected.date()
            iso_day = selected.isoformat()
            daily_date.value = format_date(iso_day)
            render_daily(iso_day)

    daily_picker = ft.DatePicker(
        value=datetime(today.year, today.month, today.day),
        on_change=on_daily_change,
    )

    def pick_daily(_: ft.ControlEvent) -> None:
        page.show_dialog(daily_picker)

    render_daily(today.isoformat())
    daily_view = ft.Column(
        controls=[
            ft.Row(
                controls=[
                    daily_date,
                    ft.IconButton(
                        icon=ft.Icons.CALENDAR_MONTH,
                        tooltip=REPORT_PICK_DATE,
                        on_click=pick_daily,
                        width=48,
                        height=48,
                    ),
                ],
                spacing=0,
            ),
            daily_cards,
        ],
        spacing=12,
    )

    month_options = [
        ft.DropdownOption(key=f"{month:02d}", text=f"{month:02d}")
        for month in range(1, 13)
    ]
    month_picker = ft.Dropdown(
        label=REPORT_MONTH,
        options=month_options,
        value=f"{today.month:02d}",
        height=56,
        expand=True,
    )
    year_picker = ft.TextField(
        label=REPORT_YEAR,
        value=str(today.year),
        keyboard_type=ft.KeyboardType.NUMBER,
        input_filter=ft.InputFilter(regex_string=r"^[0-9]*$", allow=True),
        height=56,
        expand=True,
    )
    monthly_cards = ft.Column(spacing=8)
    monthly_details = ft.Column(spacing=8)
    chart_container = ft.Container(expand=True)

    def name_rows(title: str, mapping: dict, commission: bool = False) -> ft.Card:
        rows = []
        for name, values in mapping.items():
            if isinstance(values, dict):
                amount = format_money(values["commission"]) if commission else str(values["count"])
                row_text = f"{name}: {amount}"
            else:
                row_text = f"{name}: {values}"
            rows.append(ft.Text(row_text, rtl=False))
        return card(ft.Column(controls=rows or [ft.Text("-")], spacing=6), title=title)

    def build_chart(year: int) -> ft.Control:
        values = report_service.monthly_commission_series(con, year)
        try:
            import flet_charts as fch

            groups = [
                fch.BarChartGroup(
                    x=index,
                    rods=[
                        fch.BarChartRod(
                            from_y=0,
                            to_y=value,
                            width=14,
                            color=ft.Colors.GREEN_700,
                            tooltip=str(value),
                        )
                    ],
                )
                for index, value in enumerate(values)
            ]
            labels = [
                fch.ChartAxisLabel(value=index, label=ft.Text(str(index + 1), size=11))
                for index in range(12)
            ]
            return fch.BarChart(
                groups=groups,
                border=ft.Border.all(1, ft.Colors.GREEN_100),
                bgcolor=ft.Colors.WHITE,
                expand=True,
                min_y=0,
                bottom_axis=fch.ChartAxis(
                    labels=labels,
                    label_size=24,
                    show_min=False,
                    show_max=False,
                ),
            )
        except ImportError:
            bars = ft.Row(
                controls=[
                    ft.Column(
                        controls=[
                            ft.Container(
                                width=18,
                                height=max(4, value // 1000) if value else 4,
                                bgcolor=ft.Colors.GREEN_700,
                                border_radius=ft.BorderRadius.all(4),
                            ),
                            ft.Text(str(index + 1), size=11),
                        ],
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        spacing=4,
                    )
                    for index, value in enumerate(values)
                ],
                alignment=ft.MainAxisAlignment.SPACE_AROUND,
                spacing=4,
                expand=True,
            )
            return ft.Container(
                height=220,
                border=ft.Border.all(1, ft.Colors.GREEN_100),
                border_radius=16,
                padding=12,
                content=ft.Column(
                    controls=[bars],
                    alignment=ft.MainAxisAlignment.END,
                    expand=True,
                ),
            )

    current_totals: dict = report_service.monthly(con, f"{today.year}-{today.month:02d}")

    def render_monthly(_: ft.ControlEvent | None = None) -> None:
        nonlocal current_totals
        try:
            year = int(year_picker.value or today.year)
            month = int(month_picker.value or today.month)
        except ValueError:
            show_message(REPORT_INVALID_DATE)
            return
        ym = f"{year}-{month:02d}"
        current_totals = report_service.monthly(con, ym)
        monthly_cards.controls = [
            ft.Row(
                controls=[
                    stat_card(REPORT_COUNT, str(current_totals["count"]), ft.Colors.GREEN_800),
                    stat_card(REPORT_KIRAYA, current_totals["kiraya"], ft.Colors.GREEN_800),
                ],
                spacing=8,
            ),
            ft.Row(
                controls=[
                    stat_card(REPORT_ADVANCE, current_totals["advance"], ft.Colors.GREEN_800),
                    stat_card(REPORT_COMMISSION, current_totals["commission"], ft.Colors.GREEN_800),
                ],
                spacing=8,
            ),
            ft.Row(
                controls=[
                    stat_card(
                        REPORT_WEIGHT,
                        f"{current_totals['weight_ton']:g}",
                        ft.Colors.GREEN_800,
                    ),
                    stat_card(
                        REPORT_ADDA_EARNING,
                        current_totals["commission"],
                        ft.Colors.GREEN_800,
                    ),
                ],
                spacing=8,
            ),
        ]
        monthly_details.controls = [
            name_rows(REPORT_BY_BROKER, current_totals["by_broker"], commission=True),
            name_rows(REPORT_BY_ROUTE, current_totals["by_route"]),
            name_rows(REPORT_BY_VEHICLE, current_totals["by_vehicle"], commission=True),
        ]
        chart_container.content = card(
            build_chart(year),
            title=REPORT_MONTHLY_CHART,
        )
        page.update()

    month_picker.on_select = render_monthly
    year_picker.on_change = render_monthly
    render_monthly()

    file_picker = ft.FilePicker()
    if hasattr(page, "services"):
        page.services.append(file_picker)

    async def export_csv(_: ft.ControlEvent) -> None:
        ym = f"{int(year_picker.value or today.year)}-{int(month_picker.value or today.month):02d}"
        csv_text = build_report_csv(ym, current_totals)
        try:
            result = await file_picker.save_file(
                dialog_title=REPORT_EXPORT_CSV,
                file_name=f"gtm-report-{ym}.csv",
                allowed_extensions=["csv"],
            )
            if not result:
                return
            path = result if isinstance(result, str) else getattr(result, "path", None)
            if not path:
                show_message(REPORT_EXPORT_FAILED)
                return
            with open(path, "w", encoding="utf-8-sig", newline="") as export_file:
                export_file.write(csv_text)
            show_message(REPORT_EXPORT_SAVED)
        except (OSError, ValueError):
            show_message(REPORT_EXPORT_FAILED)

    monthly_view = ft.Column(
        controls=[
            ft.Row(
                controls=[month_picker, year_picker],
                spacing=8,
            ),
            monthly_cards,
            chart_container,
            ft.Column(controls=monthly_details.controls, spacing=8),
            ft.FilledButton(
                content=REPORT_EXPORT_CSV,
                icon=ft.Icons.DOWNLOAD,
                on_click=export_csv,
                height=48,
            ),
        ],
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )

    return ft.Column(
        controls=[
            section_title(REPORT_TITLE),
            ft.Tabs(
                selected_index=0,
                length=2,
                content=ft.Column(
                    controls=[
                        ft.TabBar(
                            tabs=[
                                ft.Tab(label=REPORT_DAILY),
                                ft.Tab(label=REPORT_MONTHLY),
                            ],
                        ),
                        ft.TabBarView(
                            controls=[daily_view, monthly_view],
                            expand=True,
                        ),
                    ],
                    expand=True,
                ),
                expand=True,
            ),
        ],
        spacing=12,
        expand=True,
    )
