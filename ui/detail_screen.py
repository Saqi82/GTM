"""Bilti detail, payment, edit, and soft-delete actions."""

from datetime import date
from typing import Any, Awaitable, Callable

import flet as ft

from services import bilti_service
from strings_ur import (
    DETAIL_ADDA_CASH,
    DETAIL_ADVANCE,
    DETAIL_AMOUNTS,
    DETAIL_AUDIT,
    DETAIL_AUDIT_CREATE,
    DETAIL_AUDIT_DELETE,
    DETAIL_AUDIT_NEW,
    DETAIL_AUDIT_OLD,
    DETAIL_AUDIT_PAYMENT,
    DETAIL_AUDIT_UPDATE,
    DETAIL_BILTI_INFO,
    DETAIL_BILTI_NO,
    DETAIL_BROKER,
    DETAIL_DATE,
    DETAIL_DELETE,
    DETAIL_DELETE_CONFIRM,
    DETAIL_DELETE_FAILED,
    DETAIL_DELETE_TITLE,
    DETAIL_EDIT,
    DETAIL_GARI_BAQI,
    DETAIL_GARI_MILEGA,
    DETAIL_GOODS,
    DETAIL_KIRAYA,
    DETAIL_NO_AUDIT,
    DETAIL_NO_PAYMENTS,
    DETAIL_OVERPAID,
    DETAIL_PARTY_BAQI,
    DETAIL_PAYMENT_AMOUNT,
    DETAIL_PAYMENT_DATE,
    DETAIL_PAYMENT_INVALID,
    DETAIL_PAYMENT_NOTE,
    DETAIL_PAYMENT_SAVED,
    DETAIL_PAYMENTS,
    DETAIL_PAY_DRIVER,
    DETAIL_RECEIVE_PARTY,
    DETAIL_ROUTE,
    DETAIL_SHARE_IMAGE,
    DETAIL_SHARE_WHATSAPP,
    DETAIL_TITLE,
    DETAIL_VEHICLE,
    DETAIL_WEIGHT,
    DETAIL_COMMISSION,
    ENTRY_CANCEL,
    ENTRY_CONFIRM,
    LIST_ROUTE_ARROW,
)
from ui.format import format_date, format_money, parse_date
from ui.theme import card, section_title

_AUDIT_LABELS = {
    ("bilti", "create"): DETAIL_AUDIT_CREATE,
    ("bilti", "update"): DETAIL_AUDIT_UPDATE,
    ("bilti", "delete"): DETAIL_AUDIT_DELETE,
    ("payment", "create"): DETAIL_AUDIT_PAYMENT,
}


def build_detail_screen(
    page: ft.Page,
    con: Any,
    bilti_id: int,
    on_back: Callable[[], None],
    on_edit: Callable[[int], None],
    on_deleted: Callable[[], None],
    on_refresh: Callable[[], None],
    on_share: Callable[[dict], Awaitable[None]] | None = None,
    on_share_image: Callable[[dict], Awaitable[None]] | None = None,
) -> ft.Control:
    bilti = bilti_service.get_bilti(con, bilti_id)
    if bilti is None:
        raise ValueError("bilti not found")
    payments = bilti_service.list_payments(con, bilti_id)
    audit = bilti_service.get_audit(con, "bilti", bilti_id)
    for payment in payments:
        audit.extend(bilti_service.get_audit(con, "payment", payment["id"]))
    audit.sort(key=lambda entry: entry["id"])

    def show_notice(message: str) -> None:
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(DETAIL_TITLE),
                content=ft.Text(message),
                actions=[
                    ft.TextButton(
                        content=ENTRY_CANCEL,
                        on_click=lambda _: page.pop_dialog(),
                    )
                ],
            )
        )

    def info_row(label: str, value: str, ltr: bool = False) -> ft.Row:
        return ft.Row(
            controls=[
                ft.Text(label, expand=True),
                ft.Text(value, rtl=not ltr, text_align=ft.TextAlign.END),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            spacing=12,
        )

    def open_payment_dialog(direction: str) -> None:
        payment_label = (
            DETAIL_PAY_DRIVER if direction == "to_driver" else DETAIL_RECEIVE_PARTY
        )
        amount = ft.TextField(
            label=DETAIL_PAYMENT_AMOUNT,
            keyboard_type=ft.KeyboardType.NUMBER,
            input_filter=ft.InputFilter(regex_string=r"^[0-9]*$", allow=True),
        )
        payment_date = ft.TextField(
            label=DETAIL_PAYMENT_DATE,
            value=format_date(date.today().isoformat()),
            hint_text="DD.MM.YY",
        )
        note = ft.TextField(label=DETAIL_PAYMENT_NOTE, multiline=True, max_lines=3)

        def save_payment(_: ft.ControlEvent) -> None:
            try:
                amount_value = int((amount.value or "").strip())
                date_value = parse_date(payment_date.value or "")
                result = bilti_service.add_payment(
                    con,
                    bilti_id,
                    amount_value,
                    direction,
                    date_value,
                    note.value or None,
                )
            except (ValueError, TypeError):
                show_notice(DETAIL_PAYMENT_INVALID)
                return
            page.pop_dialog()
            on_refresh()
            show_notice(DETAIL_OVERPAID if result["overpaid"] else DETAIL_PAYMENT_SAVED)

        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(payment_label),
                content=ft.Column(
                    controls=[amount, payment_date, note],
                    tight=True,
                    spacing=12,
                ),
                actions=[
                    ft.TextButton(
                        content=ENTRY_CANCEL,
                        on_click=lambda _: page.pop_dialog(),
                        height=48,
                    ),
                    ft.FilledButton(
                        content=ENTRY_CONFIRM,
                        on_click=save_payment,
                        height=48,
                    ),
                ],
            )
        )

    def confirm_delete(_: ft.ControlEvent) -> None:
        def delete(_: ft.ControlEvent) -> None:
            try:
                bilti_service.delete_bilti(con, bilti_id)
            except ValueError:
                page.pop_dialog()
                show_notice(DETAIL_DELETE_FAILED)
                return
            page.pop_dialog()
            on_deleted()

        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(DETAIL_DELETE_TITLE),
                content=ft.Text(DETAIL_DELETE_CONFIRM),
                actions=[
                    ft.TextButton(
                        content=ENTRY_CANCEL,
                        on_click=lambda _: page.pop_dialog(),
                        height=48,
                    ),
                    ft.FilledButton(
                        content=DETAIL_DELETE,
                        on_click=delete,
                        height=48,
                    ),
                ],
            )
        )

    route = (
        f"{bilti.get('from_stop') or ''} {LIST_ROUTE_ARROW} "
        f"{bilti.get('to_stop') or ''}"
    ).strip()
    weight = f"{bilti['weight_ton']:g}"
    info = card(
        ft.Column(
            controls=[
                info_row(DETAIL_BILTI_NO, str(bilti["bilti_no"]), ltr=True),
                info_row(DETAIL_DATE, format_date(bilti["date"]), ltr=True),
                info_row(DETAIL_VEHICLE, bilti.get("vehicle_no") or ""),
                info_row(DETAIL_GOODS, bilti.get("goods") or ""),
                info_row(DETAIL_ROUTE, route),
                info_row(DETAIL_WEIGHT, weight, ltr=True),
                info_row(DETAIL_BROKER, bilti.get("broker_name") or ""),
                info_row(DETAIL_KIRAYA, format_money(bilti["kiraya"]), ltr=True),
                info_row(DETAIL_ADVANCE, format_money(bilti["advance"]), ltr=True),
                info_row(DETAIL_COMMISSION, format_money(bilti["commission"]), ltr=True),
            ],
            spacing=12,
        ),
        title=DETAIL_BILTI_INFO,
    )
    amounts = card(
        ft.Column(
            controls=[
                info_row(DETAIL_GARI_MILEGA, format_money(bilti["gari_milega"]), True),
                info_row(DETAIL_PARTY_BAQI, format_money(bilti["party_baqaya"]), True),
                info_row(DETAIL_GARI_BAQI, format_money(bilti["gari_baqaya"]), True),
                info_row(DETAIL_ADDA_CASH, format_money(bilti["adda_cash"]), True),
            ],
            spacing=12,
        ),
        title=DETAIL_AMOUNTS,
    )
    payment_rows = [
        card(
            ft.Column(
                controls=[
                    info_row(
                        DETAIL_PAY_DRIVER if item["direction"] == "to_driver"
                        else DETAIL_RECEIVE_PARTY,
                        format_money(item["amount"]),
                        ltr=True,
                    ),
                    info_row(DETAIL_PAYMENT_DATE, format_date(item["date"]), ltr=True),
                    *(
                        [info_row(DETAIL_PAYMENT_NOTE, item["note"])]
                        if item.get("note")
                        else []
                    ),
                ],
                spacing=8,
            )
        )
        for item in payments
    ]
    if not payment_rows:
        payment_rows.append(card(ft.Text(DETAIL_NO_PAYMENTS)))
    payment_card = card(
        ft.Column(
            controls=[
                ft.Row(
                    controls=[
                        ft.FilledButton(
                            content=DETAIL_PAY_DRIVER,
                            on_click=lambda _: open_payment_dialog("to_driver"),
                            height=48,
                            expand=True,
                        ),
                        ft.FilledTonalButton(
                            content=DETAIL_RECEIVE_PARTY,
                            on_click=lambda _: open_payment_dialog("from_party"),
                            height=48,
                            expand=True,
                        ),
                    ],
                    spacing=8,
                ),
                *payment_rows,
            ],
            spacing=8,
        ),
        title=DETAIL_PAYMENTS,
    )
    share_actions = []
    if on_share is not None:
        async def share_text(_: ft.ControlEvent) -> None:
            await on_share(bilti)

        share_actions.append(
            ft.OutlinedButton(
                content=DETAIL_SHARE_WHATSAPP,
                icon=ft.Icons.CHAT_OUTLINED,
                on_click=share_text,
                height=48,
                expand=True,
            )
        )
    if on_share_image is not None:
        async def share_image(_: ft.ControlEvent) -> None:
            await on_share_image(bilti)

        share_actions.append(
            ft.OutlinedButton(
                content=DETAIL_SHARE_IMAGE,
                icon=ft.Icons.IMAGE_OUTLINED,
                on_click=share_image,
                height=48,
                expand=True,
            )
        )
    audit_rows = []
    for entry in audit:
        label = _AUDIT_LABELS.get(
            (entry["entity"], entry["action"]), entry["action"]
        )
        details = []
        if entry.get("old_value"):
            details.append(f"{DETAIL_AUDIT_OLD}: {entry['old_value']}")
        if entry.get("new_value"):
            details.append(f"{DETAIL_AUDIT_NEW}: {entry['new_value']}")
        audit_rows.append(
            ft.ListTile(
                title=ft.Text(label),
                subtitle=ft.Text(
                    f"{entry['time']}\n" + "\n".join(details),
                    selectable=True,
                ),
                leading=ft.Icon(ft.Icons.HISTORY),
                min_height=64,
            )
        )
    if not audit_rows:
        audit_rows.append(ft.Text(DETAIL_NO_AUDIT))
    audit_card = card(
        ft.Column(controls=audit_rows, spacing=8),
        title=DETAIL_AUDIT,
    )

    return ft.Column(
        controls=[
            ft.Row(
                controls=[
                    ft.IconButton(
                        icon=ft.Icons.ARROW_BACK,
                        tooltip=ENTRY_CANCEL,
                        width=48,
                        height=48,
                        on_click=lambda _: on_back(),
                    ),
                    section_title(DETAIL_TITLE),
                ],
                spacing=8,
            ),
            *(
                [
                    ft.Row(controls=share_actions, spacing=8)
                ]
                if share_actions
                else []
            ),
            ft.Row(
                controls=[
                    ft.FilledButton(
                        content=DETAIL_EDIT,
                        icon=ft.Icons.EDIT_OUTLINED,
                        on_click=lambda _: on_edit(bilti_id),
                        height=48,
                        expand=True,
                    ),
                    ft.OutlinedButton(
                        content=DETAIL_DELETE,
                        icon=ft.Icons.DELETE_OUTLINE,
                        on_click=confirm_delete,
                        height=48,
                        expand=True,
                    ),
                ],
                spacing=8,
            ),
            info,
            amounts,
            payment_card,
            audit_card,
        ],
        spacing=12,
        expand=True,
        scroll=ft.ScrollMode.AUTO,
    )
