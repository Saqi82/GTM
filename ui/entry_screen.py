"""Fast bilti entry form. Business operations are delegated to bilti_service."""

from datetime import date, datetime
from typing import Any, Callable

import flet as ft

from db import DatabaseOperationError
from services import bilti_service
from strings_ur import (
    ENTRY_ADVANCE,
    ENTRY_AMOUNT_WARNING,
    ENTRY_BILTI_NO,
    ENTRY_BROKER,
    ENTRY_BROKER_CREATED,
    ENTRY_BROKER_NAME,
    ENTRY_CANCEL,
    ENTRY_COMMISSION,
    ENTRY_CONFIRM,
    ENTRY_CONFIRM_TITLE,
    ENTRY_CONTINUE_DUPLICATE,
    ENTRY_COPY_EMPTY,
    ENTRY_COPY_PREVIOUS,
    ENTRY_DATE,
    ENTRY_DUPLICATE_MESSAGE,
    ENTRY_DUPLICATE_TITLE,
    ENTRY_EDIT_TITLE,
    ENTRY_FROM_STOP,
    ENTRY_GARI_MILEGA,
    ENTRY_GOODS,
    ENTRY_INVALID,
    ENTRY_KIRAYA,
    ENTRY_NEW_BROKER,
    ENTRY_NEW_BROKER_TITLE,
    ENTRY_NOTE,
    ENTRY_NOTE_TITLE,
    ENTRY_PARTY_BAQI,
    ENTRY_PICK_DATE,
    ENTRY_SAVE,
    ENTRY_SAVE_NEW,
    ENTRY_SAVED,
    ENTRY_SAVED_UPDATED,
    ENTRY_SUMMARY_TITLE,
    ENTRY_TITLE,
    ENTRY_TO_STOP,
    ENTRY_USE_NEXT_NO,
    ENTRY_VEHICLE,
    ENTRY_WEIGHT,
    DB_ERROR,
)
from ui.format import format_date, format_money, parse_date
from ui.theme import card

_NEW_BROKER = "__new_broker__"


def build_entry_screen(
    page: ft.Page,
    con: Any,
    bilti_id: int | None = None,
    on_saved: Callable[[], None] | None = None,
) -> ft.Control:
    existing = bilti_service.get_bilti(con, bilti_id) if bilti_id is not None else None
    if bilti_id is not None and existing is None:
        raise ValueError("bilti not found")

    defaults = bilti_service.get_entry_defaults(con)
    brokers = bilti_service.list_brokers(con)
    own_broker_id = next((b["id"] for b in brokers if b["is_own"]), None)
    today = date.today().isoformat()
    initial = existing or {}
    current_bilti_id = bilti_id
    paid_from_party = int(initial.get("paid_from_party", 0))

    bilti_no = ft.TextField(
        label=ENTRY_BILTI_NO,
        value=str(initial.get("bilti_no", bilti_service.next_bilti_no(con))),
        keyboard_type=ft.KeyboardType.NUMBER,
        input_filter=ft.InputFilter(regex_string=r"^[0-9]*$", allow=True),
        autofocus=bilti_id is None,
        expand=True,
    )

    date_value = initial.get("date") or defaults.get("date") or today
    date_text = ft.TextField(
        label=ENTRY_DATE,
        value=format_date(date_value),
        read_only=True,
        expand=True,
    )

    def on_date_change(_: ft.ControlEvent) -> None:
        if date_picker.value:
            selected = date_picker.value
            if isinstance(selected, datetime):
                selected = (
                    selected.astimezone().date()
                    if selected.utcoffset() is not None
                    else selected.date()
                )
            date_text.value = format_date(selected.isoformat())
            page.update()

    date_picker = ft.DatePicker(
        value=datetime.fromisoformat(date_value),
        on_change=on_date_change,
        confirm_text=ENTRY_CONFIRM,
        cancel_text=ENTRY_CANCEL,
    )

    def pick_date(_: ft.ControlEvent) -> None:
        page.show_dialog(date_picker)

    vehicle = _suggestion_field(con, "vehicle_no", ENTRY_VEHICLE, initial.get("vehicle_no"))
    goods = _suggestion_field(con, "goods", ENTRY_GOODS, initial.get("goods"))
    from_stop = _suggestion_field(con, "from_stop", ENTRY_FROM_STOP, initial.get("from_stop"))
    to_stop = _suggestion_field(con, "to_stop", ENTRY_TO_STOP, initial.get("to_stop"))

    broker_field = ft.Dropdown(
        label=ENTRY_BROKER,
        value=str(initial.get("broker_id") or defaults.get("broker_id") or own_broker_id or ""),
        options=[],
        enable_filter=True,
        enable_search=True,
        editable=True,
        on_select=None,
        expand=True,
    )
    broker_by_id: dict[str, dict] = {}

    def refresh_brokers(selected_id: int | None = None) -> None:
        nonlocal brokers
        brokers = bilti_service.list_brokers(con)
        broker_by_id.clear()
        options = []
        for broker in brokers:
            key = str(broker["id"])
            broker_by_id[key] = broker
            options.append(ft.DropdownOption(key=key, text=broker["name"]))
        options.append(ft.DropdownOption(key=_NEW_BROKER, text=ENTRY_NEW_BROKER))
        broker_field.options = options
        if selected_id is not None:
            broker_field.value = str(selected_id)

    def show_message(message: str) -> None:
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(ENTRY_TITLE),
                content=ft.Text(message),
                actions=[
                    ft.TextButton(
                        content=ENTRY_CANCEL,
                        on_click=lambda _: page.pop_dialog(),
                    )
                ],
            )
        )

    def open_new_broker_dialog() -> None:
        broker_name = ft.TextField(
            label=ENTRY_BROKER_NAME,
            autofocus=True,
            on_submit=lambda _: add_broker(),
        )

        def add_broker() -> None:
            try:
                new_id = bilti_service.create_broker(con, broker_name.value or "")
            except ValueError:
                page.pop_dialog()
                show_message(ENTRY_INVALID)
                return
            page.pop_dialog()
            refresh_brokers(new_id)
            page.update()
            show_snackbar(ENTRY_BROKER_CREATED)

        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(ENTRY_NEW_BROKER_TITLE),
                content=broker_name,
                actions=[
                    ft.TextButton(
                        content=ENTRY_CANCEL,
                        on_click=lambda _: page.pop_dialog(),
                    ),
                    ft.FilledButton(content=ENTRY_CONFIRM, on_click=lambda _: add_broker()),
                ],
            )
        )

    def on_broker_select(event: ft.ControlEvent) -> None:
        if event.control.value == _NEW_BROKER:
            broker_field.value = str(initial.get("broker_id") or defaults.get("broker_id")
                                     or own_broker_id or "")
            open_new_broker_dialog()

    broker_field.on_select = on_broker_select
    refresh_brokers()

    def money_field(label: str, initial_value: int, on_change: Any = None) -> ft.TextField:
        return ft.TextField(
            label=label,
            value=str(initial_value),
            keyboard_type=ft.KeyboardType.NUMBER,
            input_filter=ft.InputFilter(regex_string=r"^[0-9]*$", allow=True),
            on_change=on_change,
            expand=True,
        )

    kiraya = money_field(ENTRY_KIRAYA, int(initial.get("kiraya", 0)))
    advance = money_field(ENTRY_ADVANCE, int(initial.get("advance", 0)))
    commission = money_field(ENTRY_COMMISSION, int(initial.get("commission", 0)))
    weight = money_field(ENTRY_WEIGHT, int(initial.get("weight_ton", 0)))
    note = ft.TextField(
        label=ENTRY_NOTE,
        value=initial.get("note") or "",
        multiline=True,
        min_lines=2,
        max_lines=4,
    )
    header = ft.Text(
        ENTRY_EDIT_TITLE if current_bilti_id is not None else ENTRY_TITLE,
        size=22,
        weight=ft.FontWeight.BOLD,
    )
    warning = ft.Text(
        ENTRY_AMOUNT_WARNING,
        color=ft.Colors.RED_800,
        visible=False,
    )
    gari_summary = ft.Text(size=22, weight=ft.FontWeight.BOLD, rtl=False)
    party_summary = ft.Text(size=22, weight=ft.FontWeight.BOLD, rtl=False)
    summary_highlight = ft.Container(
        padding=12,
        border_radius=12,
        bgcolor=ft.Colors.GREEN_50,
        content=ft.Row(
            controls=[
                ft.Column(
                    controls=[
                        ft.Text(ENTRY_GARI_MILEGA),
                        gari_summary,
                        ft.Text(ENTRY_PARTY_BAQI),
                        party_summary,
                        warning,
                    ],
                    spacing=8,
                    expand=True,
                )
            ],
            spacing=0,
        ),
    )

    def digits(field: ft.TextField) -> int:
        value = (field.value or "").strip()
        return int(value) if value else 0

    def refresh_summary(_: ft.ControlEvent | None = None) -> None:
        try:
            hire, paid, fee = digits(kiraya), digits(advance), digits(commission)
        except ValueError:
            hire = paid = fee = 0
        summary = bilti_service.entry_summary(hire, paid, fee, paid_from_party)
        exceeds = fee > hire or paid > hire
        gari_summary.value = format_money(summary["gari_milega"])
        party_summary.value = format_money(summary["party_baqaya"])
        gari_summary.color = ft.Colors.RED_800 if exceeds else ft.Colors.GREEN_800
        party_summary.color = ft.Colors.RED_800 if exceeds else ft.Colors.GREEN_800
        summary_highlight.bgcolor = ft.Colors.RED_50 if exceeds else ft.Colors.GREEN_50
        warning.visible = exceeds
        page.update()

    for field in (kiraya, advance, commission):
        field.on_change = refresh_summary
    refresh_summary()

    snackbar_control: ft.SnackBar | None = None

    def read_form() -> dict:
        try:
            number = digits(bilti_no)
            entered_date = parse_date(date_text.value or "")
            hire, paid, fee = (
                digits(kiraya),
                digits(advance),
                digits(commission),
            )
            tons_text = (weight.value or "").strip()
            tons = int(tons_text) if tons_text else 0
            if tons < 0 or tons > 10_000:
                raise ValueError
        except (ValueError, TypeError):
            raise ValueError(ENTRY_INVALID) from None
        if number <= 0:
            raise ValueError(ENTRY_INVALID)
        broker_id = int(broker_field.value) if broker_field.value in broker_by_id else None
        return {
            "bilti_no": number,
            "date": entered_date,
            "vehicle_no": vehicle.value or "",
            "goods": goods.value or "",
            "from_stop": from_stop.value or "",
            "to_stop": to_stop.value or "",
            "weight_ton": tons,
            "broker_id": broker_id,
            "kiraya": hire,
            "advance": paid,
            "commission": fee,
            "note": note.value or "",
        }

    def show_snackbar(message: str) -> None:
        nonlocal snackbar_control
        if snackbar_control is None:
            snackbar_control = ft.SnackBar(content=ft.Text(message), duration=3000)
            page.overlay.append(snackbar_control)
        else:
            snackbar_control.content = ft.Text(message)
        snackbar_control.open = True
        page.update()

    def reset_for_new() -> None:
        nonlocal current_bilti_id, paid_from_party
        current_bilti_id = None
        paid_from_party = 0
        header.value = ENTRY_TITLE
        bilti_no.value = str(bilti_service.next_bilti_no(con))
        remembered = bilti_service.get_entry_defaults(con)
        date_text.value = format_date(remembered.get("date") or date.today().isoformat())
        vehicle.value = ""
        goods.value = ""
        from_stop.value = ""
        to_stop.value = ""
        kiraya.value = "0"
        advance.value = "0"
        commission.value = "0"
        weight.value = "0"
        note.value = ""
        broker_field.value = str(remembered.get("broker_id") or own_broker_id or "")
        refresh_summary()
        page.update()

    def persist_form(data: dict, save_new: bool) -> None:
        nonlocal current_bilti_id
        was_edit = current_bilti_id is not None
        try:
            if current_bilti_id is None:
                current_bilti_id = bilti_service.create_bilti(con, data)
                success_message = ENTRY_SAVED
            else:
                bilti_service.update_bilti(con, current_bilti_id, data)
                success_message = ENTRY_SAVED_UPDATED
            bilti_service.remember_entry_defaults(con, data["date"], data["broker_id"])
        except DatabaseOperationError:
            show_message(DB_ERROR)
            return
        except ValueError:
            show_message(ENTRY_INVALID)
            return
        header.value = ENTRY_EDIT_TITLE
        page.pop_dialog()
        show_snackbar(success_message)
        if save_new:
            reset_for_new()
        elif was_edit and on_saved is not None:
            on_saved()

    def confirm_save(save_new: bool, data: dict) -> None:
        summary = bilti_service.entry_summary(
            data["kiraya"], data["advance"], data["commission"], paid_from_party
        )
        details = ft.Column(
            controls=[
                ft.Text(f"{ENTRY_BILTI_NO}: {data['bilti_no']}", rtl=False),
                ft.Text(f"{ENTRY_DATE}: {format_date(data['date'])}", rtl=False),
                ft.Text(f"{ENTRY_GARI_MILEGA}: {format_money(summary['gari_milega'])}"),
                ft.Text(f"{ENTRY_PARTY_BAQI}: {format_money(summary['party_baqaya'])}"),
            ],
            tight=True,
            spacing=8,
        )
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(ENTRY_CONFIRM_TITLE),
                content=details,
                actions=[
                    ft.TextButton(
                        content=ENTRY_CANCEL,
                        on_click=lambda _: page.pop_dialog(),
                    ),
                    ft.FilledButton(
                        content=ENTRY_CONFIRM,
                        on_click=lambda _: persist_form(data, save_new),
                    ),
                ],
            )
        )

    def duplicate_warning(save_new: bool, data: dict) -> None:
        def use_next(_: ft.ControlEvent) -> None:
            page.pop_dialog()
            data["bilti_no"] = bilti_service.next_bilti_no(con)
            bilti_no.value = str(data["bilti_no"])
            page.update()
            confirm_save(save_new, data)

        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(ENTRY_DUPLICATE_TITLE),
                content=ft.Text(ENTRY_DUPLICATE_MESSAGE),
                actions=[
                    ft.TextButton(
                        content=ENTRY_CANCEL,
                        on_click=lambda _: page.pop_dialog(),
                    ),
                    ft.TextButton(
                        content=ENTRY_CONTINUE_DUPLICATE,
                        on_click=lambda _: (page.pop_dialog(), confirm_save(save_new, data)),
                    ),
                    ft.FilledButton(content=ENTRY_USE_NEXT_NO, on_click=use_next),
                ],
            )
        )

    def begin_save(save_new: bool) -> None:
        try:
            data = read_form()
        except ValueError as error:
            show_message(str(error))
            return
        if bilti_service.is_duplicate(con, data["bilti_no"], current_bilti_id):
            duplicate_warning(save_new, data)
        else:
            confirm_save(save_new, data)

    def copy_previous(_: ft.ControlEvent) -> None:
        copied = bilti_service.copy_previous(con)
        if not copied:
            show_snackbar(ENTRY_COPY_EMPTY)
            return
        vehicle.value = copied.get("vehicle_no") or ""
        goods.value = copied.get("goods") or ""
        from_stop.value = copied.get("from_stop") or ""
        to_stop.value = copied.get("to_stop") or ""
        broker_field.value = str(copied.get("broker_id") or own_broker_id or "")
        page.update()

    summary_card = card(summary_highlight, title=ENTRY_SUMMARY_TITLE)

    fields = ft.Column(
        controls=[
            header,
            card(
                ft.Row(
                    controls=[
                        bilti_no,
                        ft.Row(
                            controls=[
                                date_text,
                                ft.IconButton(
                                    icon=ft.Icons.CALENDAR_MONTH,
                                    tooltip=ENTRY_PICK_DATE,
                                    on_click=pick_date,
                                    width=48,
                                    height=48,
                                ),
                            ],
                            expand=True,
                            spacing=0,
                        ),
                    ],
                    spacing=8,
                )
            ),
            card(ft.Column(controls=[vehicle, goods, weight], spacing=12)),
            card(ft.Row(controls=[from_stop, to_stop], spacing=8)),
            card(broker_field),
            card(ft.Column(controls=[kiraya, advance, commission], spacing=12)),
            summary_card,
            card(note, title=ENTRY_NOTE_TITLE),
        ],
        spacing=12,
        scroll=ft.ScrollMode.AUTO,
        expand=True,
    )
    actions = ft.BottomAppBar(
        content=ft.Row(
            controls=[
                ft.FilledButton(
                    content=ENTRY_SAVE,
                    on_click=lambda _: begin_save(False),
                    height=48,
                    expand=True,
                ),
                ft.FilledTonalButton(
                    content=ENTRY_SAVE_NEW,
                    on_click=lambda _: begin_save(True),
                    height=48,
                    expand=True,
                ),
                ft.OutlinedButton(
                    content=ENTRY_COPY_PREVIOUS,
                    on_click=copy_previous,
                    height=48,
                    expand=True,
                ),
            ],
            spacing=6,
        ),
        height=64,
        padding=ft.Padding.symmetric(horizontal=8, vertical=4),
    )
    return ft.Column(controls=[fields, actions], spacing=0, expand=True)


def _suggestion_field(con: Any, name: str, label: str, value: str | None) -> ft.Dropdown:
    return ft.Dropdown(
        label=label,
        value=value or "",
        options=[
            ft.DropdownOption(key=item, text=item)
            for item in bilti_service.suggestions(con, name)
        ],
        enable_filter=True,
        enable_search=True,
        editable=True,
        expand=True,
    )
