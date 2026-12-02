import asyncio
import os
import sqlite3
import tempfile

import flet as ft

import db
from brand import APP_NAME, APP_SHORT_NAME, TAGLINE
from services import backup_service, settings_service
from strings_ur import (
    CLOSE,
    PIN_BACKSPACE,
    PIN_CLEAR,
    PIN_CONFIRM_TITLE,
    PIN_CREATE_TITLE,
    PIN_ENTER_TITLE,
    PIN_FORGOT_WARNING,
    PIN_INCORRECT,
    PIN_MISMATCH,
    PIN_SETUP_WARNING,
    PLACEHOLDER,
    RESTORE_BACKUP,
    RESTORE_FAILED,
    RESTORE_INVALID_FILE,
    RESTORE_PICKER_TITLE,
    RESTORE_SUCCESS,
    SETTINGS_DESCRIPTION,
    SETTINGS_TITLE,
    STAT_SAMPLE,
    TAB_ACCOUNTS,
    TAB_NEW_BILTI,
    TAB_RECORDS,
    TAB_REPORTS,
)
from ui.theme import card, configure_page, section_title


def main(page: ft.Page) -> None:
    con = db.connect()
    file_picker = ft.FilePicker()
    pin_entry = ""
    expected_pin = None
    active_tab = 0
    main_content = None

    page.title = APP_NAME
    page.padding = 0
    configure_page(page)

    def show_notice(message: str) -> None:
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(SETTINGS_TITLE),
                content=ft.Text(message),
                actions=[
                    ft.TextButton(
                        content=CLOSE,
                        on_click=lambda _: page.pop_dialog(),
                    )
                ],
            )
        )

    async def restore_backup(_: ft.ControlEvent) -> None:
        nonlocal con
        page.pop_dialog()
        temporary_path = None
        try:
            selected = await file_picker.pick_files(
                dialog_title=RESTORE_PICKER_TITLE,
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["db"],
                allow_multiple=False,
                with_data=True,
            )
            if not selected:
                return
            backup_file = selected[0]
            if backup_file.bytes is None:
                raise ValueError(RESTORE_INVALID_FILE)

            with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as target:
                target.write(backup_file.bytes)
                temporary_path = target.name

            backup_service.validate_backup(temporary_path)
            db_path = db.get_db_path()
            con.close()
            con = None
            try:
                backup_service.restore(
                    db_path,
                    temporary_path,
                    os.path.join(os.path.dirname(db_path) or ".", "restore_safety"),
                )
            finally:
                if con is None:
                    con = db.connect()

            render_pin_screen(RESTORE_SUCCESS)
        except (OSError, ValueError, sqlite3.Error) as error:
            if con is None:
                con = db.connect()
            if str(error) == RESTORE_INVALID_FILE:
                show_notice(RESTORE_INVALID_FILE)
            else:
                show_notice(RESTORE_FAILED)
        finally:
            if temporary_path and os.path.exists(temporary_path):
                os.remove(temporary_path)

    def open_settings(_: ft.ControlEvent) -> None:
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(SETTINGS_TITLE),
                content=ft.Text(SETTINGS_DESCRIPTION),
                actions=[
                    ft.TextButton(
                        content=RESTORE_BACKUP,
                        on_click=restore_backup,
                    ),
                    ft.TextButton(
                        content=CLOSE,
                        on_click=lambda _: page.pop_dialog(),
                    ),
                ],
            )
        )

    def render_splash() -> None:
        page.clean()
        page.appbar = None
        page.navigation_bar = None
        page.vertical_alignment = ft.MainAxisAlignment.CENTER
        page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
        page.add(
            ft.Column(
                controls=[
                    ft.Icon(
                        ft.Icons.LOCAL_SHIPPING,
                        size=68,
                        color=ft.Colors.GREEN_800,
                    ),
                    ft.Text(
                        APP_SHORT_NAME,
                        size=56,
                        weight=ft.FontWeight.BOLD,
                        text_align=ft.TextAlign.CENTER,
                        rtl=False,
                    ),
                    ft.Text(
                        APP_NAME,
                        size=20,
                        text_align=ft.TextAlign.CENTER,
                        rtl=False,
                    ),
                    ft.Text(
                        TAGLINE,
                        size=16,
                        text_align=ft.TextAlign.CENTER,
                        rtl=False,
                    ),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=12,
            )
        )

    def render_pin_screen(message: str = "") -> None:
        nonlocal pin_entry, expected_pin
        pin_entry = ""
        expected_pin = None
        setup = not settings_service.has_pin(con)
        pin_mode = "create" if setup else "enter"
        feedback = ft.Text(message, color=ft.Colors.ERROR, text_align=ft.TextAlign.CENTER)
        pin_display = ft.Text(
            "○  ○  ○  ○",
            size=24,
            text_align=ft.TextAlign.CENTER,
            rtl=False,
        )
        title = ft.Text(
            PIN_CREATE_TITLE if setup else PIN_ENTER_TITLE,
            size=22,
            weight=ft.FontWeight.W_600,
            text_align=ft.TextAlign.CENTER,
        )

        def update_entry() -> None:
            pin_display.value = "  ".join(
                "●" if index < len(pin_entry) else "○" for index in range(4)
            )
            page.update()

        def create_digit_handler(digit: str):
            async def handle_digit(_: ft.ControlEvent) -> None:
                nonlocal pin_entry, expected_pin, pin_mode
                if len(pin_entry) >= 4:
                    return
                pin_entry += digit
                update_entry()
                if len(pin_entry) != 4:
                    return

                entered = pin_entry
                if pin_mode == "create":
                    expected_pin = entered
                    pin_entry = ""
                    pin_mode = "confirm"
                    title.value = PIN_CONFIRM_TITLE
                    feedback.value = ""
                    update_entry()
                elif pin_mode == "confirm":
                    if entered == expected_pin:
                        settings_service.set_pin(con, entered)
                        render_main()
                    else:
                        expected_pin = None
                        pin_entry = ""
                        pin_mode = "create"
                        title.value = PIN_CREATE_TITLE
                        feedback.value = PIN_MISMATCH
                        update_entry()
                elif settings_service.verify_pin(con, entered):
                    render_main()
                else:
                    pin_entry = ""
                    feedback.value = PIN_INCORRECT
                    update_entry()

            return handle_digit

        async def clear_entry(_: ft.ControlEvent) -> None:
            nonlocal pin_entry
            pin_entry = ""
            feedback.value = ""
            update_entry()

        async def backspace(_: ft.ControlEvent) -> None:
            nonlocal pin_entry
            pin_entry = pin_entry[:-1]
            update_entry()

        pad_rows = []
        digits = (("1", "2", "3"), ("4", "5", "6"), ("7", "8", "9"))
        for row in digits:
            pad_rows.append(
                ft.Row(
                    controls=[
                        ft.FilledButton(
                            content=digit,
                            width=64,
                            height=48,
                            on_click=create_digit_handler(digit),
                        )
                        for digit in row
                    ],
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=12,
                )
            )
        pad_rows.append(
            ft.Row(
                controls=[
                    ft.TextButton(
                        content=PIN_CLEAR,
                        tooltip=PIN_CLEAR,
                        width=64,
                        height=48,
                        on_click=clear_entry,
                    ),
                    ft.FilledButton(
                        content="0",
                        width=64,
                        height=48,
                        on_click=create_digit_handler("0"),
                    ),
                    ft.IconButton(
                        icon=ft.Icons.BACKSPACE_OUTLINED,
                        tooltip=PIN_BACKSPACE,
                        width=64,
                        height=48,
                        on_click=backspace,
                    ),
                ],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=12,
            )
        )

        warning = PIN_SETUP_WARNING if setup else PIN_FORGOT_WARNING
        page.clean()
        page.appbar = None
        page.navigation_bar = None
        page.vertical_alignment = ft.MainAxisAlignment.CENTER
        page.horizontal_alignment = ft.CrossAxisAlignment.CENTER
        page.add(
            ft.Column(
                controls=[
                    ft.Text(
                        APP_SHORT_NAME,
                        size=40,
                        weight=ft.FontWeight.BOLD,
                        text_align=ft.TextAlign.CENTER,
                        rtl=False,
                    ),
                    ft.Text(
                        TAGLINE,
                        size=15,
                        text_align=ft.TextAlign.CENTER,
                        rtl=False,
                    ),
                    card(
                        ft.Column(
                            controls=[
                                title,
                                pin_display,
                                ft.Column(controls=pad_rows, spacing=8),
                                feedback,
                                ft.Text(warning, size=13, text_align=ft.TextAlign.CENTER),
                                ft.TextButton(
                                    content=RESTORE_BACKUP,
                                    on_click=restore_backup,
                                ),
                            ],
                            spacing=14,
                            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        )
                    ),
                ],
                width=360,
                spacing=16,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                scroll=ft.ScrollMode.AUTO,
            )
        )

    def tab_content(index: int) -> ft.Control:
        titles = (
            TAB_NEW_BILTI,
            TAB_RECORDS,
            TAB_ACCOUNTS,
            TAB_REPORTS,
        )
        content = [
            section_title(titles[index]),
            card(
                ft.Column(
                    controls=[
                        ft.Text(PLACEHOLDER),
                        *(
                            [
                                ft.Text(STAT_SAMPLE, size=13),
                                ft.Text("TLD 973", size=20, rtl=False),
                            ]
                            if index == 1
                            else []
                        ),
                    ],
                    spacing=12,
                )
            ),
        ]
        return ft.Column(controls=content, spacing=16)

    def render_main() -> None:
        nonlocal active_tab, main_content
        page.clean()
        page.vertical_alignment = ft.MainAxisAlignment.START
        page.horizontal_alignment = ft.CrossAxisAlignment.STRETCH
        page.appbar = ft.AppBar(
            title=ft.Text(APP_SHORT_NAME, rtl=False),
            actions=[
                ft.IconButton(
                    icon=ft.Icons.SETTINGS_OUTLINED,
                    tooltip=SETTINGS_TITLE,
                    on_click=open_settings,
                )
            ],
        )
        navigation = ft.NavigationBar(
            selected_index=active_tab,
            destinations=[
                ft.NavigationBarDestination(
                    icon=ft.Icons.ADD_CIRCLE_OUTLINE,
                    label=TAB_NEW_BILTI,
                ),
                ft.NavigationBarDestination(
                    icon=ft.Icons.RECEIPT_LONG_OUTLINED,
                    label=TAB_RECORDS,
                ),
                ft.NavigationBarDestination(
                    icon=ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED,
                    label=TAB_ACCOUNTS,
                ),
                ft.NavigationBarDestination(
                    icon=ft.Icons.ASSESSMENT_OUTLINED,
                    label=TAB_REPORTS,
                ),
            ],
            on_change=change_tab,
            label_behavior=ft.NavigationBarLabelBehavior.ALWAYS_SHOW,
        )
        page.navigation_bar = navigation
        main_content = ft.Container(
            expand=True,
            padding=16,
            content=tab_content(active_tab),
        )
        page.add(main_content)

    def change_tab(event: ft.ControlEvent) -> None:
        nonlocal active_tab
        active_tab = event.control.selected_index
        if main_content is None:
            raise RuntimeError("Main navigation content has not been initialized")
        main_content.content = tab_content(active_tab)
        page.update()

    async def continue_after_splash() -> None:
        await asyncio.sleep(1.5)
        render_pin_screen()

    render_splash()
    page.run_task(continue_after_splash)


if __name__ == "__main__":
    ft.run(
        main,
        host="0.0.0.0",
        port=8550,
        view=ft.AppView.WEB_BROWSER,
    )
