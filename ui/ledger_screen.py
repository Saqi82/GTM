"""Ledger views. Amounts and running balances come from report_service."""

from typing import Any, Callable

import flet as ft

from services import bilti_service, report_service
from strings_ur import (
    LEDGER_BALANCE,
    LEDGER_BROKER,
    LEDGER_COMMISSION,
    LEDGER_DAYS,
    LEDGER_GARI,
    LEDGER_GARI_DENA,
    LEDGER_KIRAYA,
    LEDGER_NO_DENA,
    LEDGER_NO_LINES,
    LEDGER_NO_PARTY,
    LEDGER_PARTY,
    LEDGER_PARTY_BAQAYA,
    LEDGER_PICK_BROKER,
    LEDGER_PICK_VEHICLE,
    LEDGER_TITLE,
    LEDGER_TRIPS,
    EMPTY_LEDGER_ACTION,
)
from ui.format import format_date, format_money
from ui.theme import card, section_title, stat_card


def build_ledger_screen(
    page: ft.Page,
    con: Any,
    on_new: Callable[[], None] | None = None,
) -> ft.Control:
    vehicle_list = bilti_service.suggestions(con, "vehicle_no")

    gari_lines = ft.Column(spacing=8, scroll=ft.ScrollMode.AUTO)
    gari_balance = ft.Text("0", size=22, weight=ft.FontWeight.BOLD, rtl=False)

    def render_gari(vehicle: str) -> None:
        ledger = report_service.gari_ledger(con, vehicle)
        controls = []
        for line in ledger["lines"]:
            controls.append(
                card(
                    ft.Column(
                        controls=[
                            ft.Row(
                                controls=[
                                    ft.Text(str(line["bilti_no"]), weight=ft.FontWeight.BOLD, rtl=False),
                                    ft.Text(format_date(line["date"]), rtl=False),
                                ],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            ),
                            ft.Text(
                                f"{LEDGER_KIRAYA}: {format_money(line['kiraya'])}  "
                                f"{LEDGER_COMMISSION}: {format_money(line['commission'])}",
                                rtl=False,
                            ),
                            ft.Text(
                                f"{LEDGER_GARI}: {format_money(line['gari_milega'])}  "
                                f"{LEDGER_BALANCE}: {format_money(line['balance'])}",
                                rtl=False,
                            ),
                        ],
                        spacing=6,
                    )
                )
            )
        if not controls:
            controls.append(card(ft.Column(
                controls=[
                    ft.Text(LEDGER_NO_LINES),
                    *([ft.FilledButton(
                        content=EMPTY_LEDGER_ACTION,
                        on_click=lambda _: on_new(),
                        height=48,
                    )] if on_new else []),
                ],
                spacing=8,
            )))
        gari_lines.controls = controls
        gari_balance.value = format_money(ledger["balance"])
        page.update()

    vehicle_picker = ft.Dropdown(
        label=LEDGER_PICK_VEHICLE,
        options=[ft.DropdownOption(key=v, text=v) for v in vehicle_list],
        value=vehicle_list[0] if vehicle_list else None,
        editable=True,
        enable_filter=True,
        on_select=lambda _: render_gari(vehicle_picker.value or "") if vehicle_picker.value else None,
        height=56,
    )
    if vehicle_list:
        render_gari(vehicle_list[0])

    gari_view = ft.Column(
        controls=[
            vehicle_picker,
            card(ft.Column(controls=[ft.Text(LEDGER_BALANCE), gari_balance], spacing=6)),
            gari_lines,
        ],
        spacing=12,
        expand=True,
    )

    dena_lines = ft.Column(spacing=8)
    for item in report_service.gari_dena_list(con):
        dena_lines.controls.append(
            card(
                ft.Row(
                    controls=[
                        ft.Text(item["vehicle"], weight=ft.FontWeight.W_600),
                        ft.Text(format_money(item["baqaya"]), weight=ft.FontWeight.BOLD, rtl=False),
                    ],
                    alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                )
            )
        )
    if not dena_lines.controls:
        dena_lines.controls.append(card(ft.Text(LEDGER_NO_DENA)))

    brokers = bilti_service.list_brokers(con)
    broker_summary = ft.Column(spacing=8)

    def render_broker(broker_id: int) -> None:
        ledger = report_service.broker_ledger(con, broker_id)
        broker_summary.controls = [
            ft.Row(
                controls=[
                    stat_card(LEDGER_TRIPS, ledger["trips"], ft.Colors.GREEN_800),
                    stat_card(LEDGER_KIRAYA, ledger["kiraya"], ft.Colors.GREEN_800),
                ],
                spacing=8,
            ),
            ft.Row(
                controls=[
                    stat_card(LEDGER_COMMISSION, ledger["commission"], ft.Colors.GREEN_800),
                    stat_card(LEDGER_PARTY_BAQAYA, ledger["party_baqaya"], ft.Colors.RED_800),
                ],
                spacing=8,
            ),
        ]
        page.update()

    broker_picker = ft.Dropdown(
        label=LEDGER_PICK_BROKER,
        options=[ft.DropdownOption(key=str(b["id"]), text=b["name"]) for b in brokers],
        value=str(brokers[0]["id"]) if brokers else None,
        enable_filter=True,
        on_select=lambda _: render_broker(int(broker_picker.value))
        if broker_picker.value else None,
        height=56,
    )
    if brokers:
        render_broker(brokers[0]["id"])

    broker_view = ft.Column(
        controls=[broker_picker, broker_summary],
        spacing=12,
        expand=True,
    )

    party_lines = ft.Column(spacing=8)
    for item in report_service.party_lena_list(con):
        chip_color = (
            (ft.Colors.RED_50, ft.Colors.RED_800)
            if item["red_flag"]
            else (ft.Colors.ORANGE_50, ft.Colors.ORANGE_900)
        )
        party_lines.controls.append(
            card(
                ft.Column(
                    controls=[
                        ft.Row(
                            controls=[
                                ft.Text(str(item["bilti_no"]), weight=ft.FontWeight.BOLD, rtl=False),
                                ft.Container(
                                    padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                                    border_radius=20,
                                    bgcolor=chip_color[0],
                                    content=ft.Text(
                                        f"{item['bucket']} • {item['days']} {LEDGER_DAYS}",
                                        color=chip_color[1],
                                        size=12,
                                    ),
                                ),
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        ),
                        ft.Text(item["broker"]),
                        ft.Text(format_money(item["baqaya"]), weight=ft.FontWeight.BOLD, rtl=False),
                    ],
                    spacing=6,
                )
            )
        )
    if not party_lines.controls:
        party_lines.controls.append(card(ft.Text(LEDGER_NO_PARTY)))

    return ft.Column(
        controls=[
            section_title(LEDGER_TITLE),
            ft.Tabs(
                selected_index=0,
                length=4,
                content=ft.Column(
                    controls=[
                        ft.TabBar(
                            tabs=[
                                ft.Tab(label=LEDGER_GARI),
                                ft.Tab(label=LEDGER_GARI_DENA),
                                ft.Tab(label=LEDGER_BROKER),
                                ft.Tab(label=LEDGER_PARTY),
                            ],
                        ),
                        ft.TabBarView(
                            controls=[gari_view, dena_lines, broker_view, party_lines],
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
