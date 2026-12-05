import asyncio
import os
import sqlite3
import tempfile
from urllib.parse import quote

import flet as ft

import db
from brand import APP_NAME, APP_SHORT_NAME, TAGLINE
from services import backup_service, export_service, settings_service
from strings_ur import (
    BACKUP_DUE_MESSAGE,
    BACKUP_DUE_TITLE,
    CLOSE,
    DB_ERROR,
    DETAIL_IMAGE_FAILED,
    DETAIL_SHARE_FAILED,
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
    SETTINGS_TITLE,
    DETAIL_SHARE_IMAGE,
    LANGUAGE_ENGLISH,
    LANGUAGE_TITLE,
    LANGUAGE_URDU,
    STAT_SAMPLE,
    TAB_ACCOUNTS,
    TAB_NEW_BILTI,
    TAB_RECORDS,
    TAB_REPORTS,
)
from ui.detail_screen import build_detail_screen
from ui.entry_screen import build_entry_screen
from ui.ledger_screen import build_ledger_screen
from ui.list_screen import build_list_screen
from ui.report_screen import build_report_screen
from ui.settings_screen import build_settings_screen
from ui.theme import card, configure_page, section_title
from ui.localization import localize_control


def main(page: ft.Page) -> None:
    try:
        con = db.connect()
    except db.DatabaseOperationError:
        con = None
    file_picker = ft.FilePicker()
    share = ft.Share()
    url_launcher = ft.UrlLauncher()
    page.services.append(file_picker)
    page.services.extend([share, url_launcher])
    pin_entry = ""
    expected_pin = None
    active_tab = 0
    main_content = None
    backup_prompt_shown = False

    page.title = APP_NAME
    page.padding = 0
    configure_page(page)
    current_language = settings_service.get(con, "app_language", "ur")
    if current_language not in ("ur", "en"):
        current_language = "ur"
    page.rtl = current_language == "ur"

    def language_label(text_ur: str, text_en: str) -> str:
        return text_en if current_language == "en" else text_ur

    def localize(control):
        return localize_control(control, current_language)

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
        if main_content is None:
            raise RuntimeError("Main navigation content has not been initialized")
        previous_content = main_content.content

        def go_back() -> None:
            main_content.content = previous_content
            page.update()

        main_content.content = localize(build_settings_screen(
            page,
            con,
            file_picker,
            share,
            go_back,
            restore_backup,
        ))
        page.update()

    def show_backup_due() -> None:
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(BACKUP_DUE_TITLE),
                content=ft.Text(BACKUP_DUE_MESSAGE),
                actions=[
                    ft.TextButton(
                        content=CLOSE,
                        on_click=lambda _: page.pop_dialog(),
                        height=48,
                    ),
                    ft.FilledButton(
                        content=BACKUP_DUE_TITLE,
                        on_click=lambda _: (
                            page.pop_dialog(),
                            open_settings(None),
                        ),
                        height=48,
                    ),
                ],
            )
        )

    async def share_bilti(bilti: dict) -> None:
        try:
            message = export_service.bilti_share_text(bilti)
            url = "https://wa.me/?text=" + quote(message, safe="")
            await url_launcher.launch_url(
                url,
                mode=ft.LaunchMode.EXTERNAL_APPLICATION,
            )
        except (OSError, RuntimeError, ValueError):
            show_notice(DETAIL_SHARE_FAILED)

    async def share_bilti_image(bilti: dict) -> None:
        try:
            image_data = export_service.bilti_image_png(bilti)
            await share.share_files(
                [
                    ft.ShareFile.from_bytes(
                        image_data,
                        mime_type="image/png",
                        name=f"gtm-bilti-{bilti['bilti_no']}.png",
                    )
                ],
                title=DETAIL_SHARE_IMAGE,
            )
        except (ImportError, OSError, RuntimeError, ValueError):
            show_notice(DETAIL_IMAGE_FAILED)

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
                        semantics_label=APP_SHORT_NAME,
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
            (
                "Create your 4-digit PIN" if setup else "Enter your PIN"
            ) if current_language == "en" else
            (PIN_CREATE_TITLE if setup else PIN_ENTER_TITLE),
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

        if current_language == "en":
            warning = (
                "The PIN cannot be recovered if forgotten. Restore a backup to regain access."
                if setup
                else "Forgot your PIN? Restore a backup to regain access."
            )
        else:
            warning = PIN_SETUP_WARNING if setup else PIN_FORGOT_WARNING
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
                        size=44,
                        color=ft.Colors.GREEN_800,
                        semantics_label=APP_SHORT_NAME,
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

    def show_list() -> None:
        if main_content is None:
            raise RuntimeError("Main navigation content has not been initialized")
        main_content.content = localize(build_list_screen(
            page,
            con,
            on_open=show_detail,
            on_new=show_new_entry,
        ))
        page.update()

    def show_detail(bilti_id: int) -> None:
        if main_content is None:
            raise RuntimeError("Main navigation content has not been initialized")
        main_content.content = localize(build_detail_screen(
            page,
            con,
            bilti_id,
            on_back=show_list,
            on_edit=show_edit,
            on_deleted=show_list,
            on_refresh=lambda: show_detail(bilti_id),
            on_share=share_bilti,
            on_share_image=share_bilti_image,
        ))
        page.update()

    def show_new_entry() -> None:
        nonlocal active_tab
        active_tab = 0
        if main_content is None:
            raise RuntimeError("Main navigation content has not been initialized")
        page.navigation_bar.selected_index = active_tab
        main_content.content = localize(build_entry_screen(page, con))
        page.update()

    def show_edit(bilti_id: int) -> None:
        if main_content is None:
            raise RuntimeError("Main navigation content has not been initialized")
        main_content.content = localize(build_entry_screen(
            page,
            con,
            bilti_id,
            on_saved=lambda: show_detail(bilti_id),
        ))
        page.update()

    def select_language(language: str) -> None:
        nonlocal current_language
        if language not in ("ur", "en"):
            return
        current_language = language
        settings_service.set(con, "app_language", language)
        page.rtl = language == "ur"
        configure_page(page)
        if main_content is not None:
            render_main()
        else:
            render_pin_screen()

    def tab_content(index: int) -> ft.Control:
        if index == 0:
            return localize(build_entry_screen(page, con))
        if index == 1:
            return localize(build_list_screen(
                page,
                con,
                on_open=show_detail,
                on_new=show_new_entry,
            ))
        if index == 2:
            return localize(build_ledger_screen(page, con, on_new=show_new_entry))
        if index == 3:
            return localize(build_report_screen(page, con))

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
        nonlocal active_tab, main_content, backup_prompt_shown
        page.clean()
        page.vertical_alignment = ft.MainAxisAlignment.START
        page.horizontal_alignment = ft.CrossAxisAlignment.STRETCH
        page.appbar = ft.AppBar(
            title=ft.Icon(
                ft.Icons.LOCAL_SHIPPING,
                size=28,
                color=ft.Colors.GREEN_800,
                semantics_label=APP_SHORT_NAME,
            ),
            actions=[
                ft.PopupMenuButton(
                    icon=ft.Icons.TRANSLATE,
                    tooltip=LANGUAGE_TITLE,
                    items=[
                        ft.PopupMenuItem(
                            content=ft.Text(f"{'✓ ' if current_language == 'ur' else ''}{LANGUAGE_URDU}"),
                            on_click=lambda _: select_language("ur"),
                        ),
                        ft.PopupMenuItem(
                            content=ft.Text(f"{'✓ ' if current_language == 'en' else ''}{LANGUAGE_ENGLISH}"),
                            on_click=lambda _: select_language("en"),
                        ),
                    ],
                ),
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
                    label=language_label(TAB_NEW_BILTI, "New Bilti"),
                ),
                ft.NavigationBarDestination(
                    icon=ft.Icons.RECEIPT_LONG_OUTLINED,
                    label=language_label(TAB_RECORDS, "Records"),
                ),
                ft.NavigationBarDestination(
                    icon=ft.Icons.ACCOUNT_BALANCE_WALLET_OUTLINED,
                    label=language_label(TAB_ACCOUNTS, "Accounts"),
                ),
                ft.NavigationBarDestination(
                    icon=ft.Icons.ASSESSMENT_OUTLINED,
                    label=language_label(TAB_REPORTS, "Reports"),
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
        if not backup_prompt_shown:
            backup_prompt_shown = True
            if settings_service.backup_is_due(con, 3):
                show_backup_due()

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

    async def lock_portrait() -> None:
        await page.set_allowed_device_orientations([ft.DeviceOrientation.PORTRAIT_UP])

    page.run_task(lock_portrait)


if __name__ == "__main__":
    ft.run(
        main,
        host="0.0.0.0",
        port=8550,
        view=ft.AppView.WEB_BROWSER,
    )
