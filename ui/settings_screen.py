"""Settings, backup, restore, export, and about screen."""

import sqlite3
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

import flet as ft

import db
from brand import APP_NAME, APP_VERSION
from services import backup_service, export_service, settings_service
from strings_ur import (
    ABOUT_BILTI_COUNT,
    ABOUT_BYTES,
    ABOUT_DB_SIZE,
    ABOUT_MISSING,
    ABOUT_TITLE,
    ABOUT_VERSION,
    BACKUP_FAILED,
    BACKUP_NONE,
    BACKUP_SAVE,
    BACKUP_SAVED,
    BACKUP_SHARE,
    BACKUP_SHARE_FAILED,
    BACKUP_SHARED,
    BACKUP_TIME,
    BACKUP_TITLE,
    BACKUP_UNKNOWN,
    CHANGE_PIN,
    CHANGE_PIN_CONFIRM,
    CHANGE_PIN_CURRENT,
    CHANGE_PIN_INCORRECT,
    CHANGE_PIN_INVALID,
    CHANGE_PIN_MISMATCH,
    CHANGE_PIN_NEW,
    CHANGE_PIN_SUCCESS,
    CHANGE_PIN_TITLE,
    CLOSE,
    EXPORT_ALL_DATA,
    EXPORT_ALL_FAILED,
    EXPORT_ALL_SUCCESS,
    RESTORE_ACTION,
    SETTINGS_TITLE,
)
from ui.theme import card, section_title


def _display_backup_time(value: str | None) -> str:
    if not value:
        return BACKUP_NONE
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        return BACKUP_UNKNOWN
    return parsed.astimezone().strftime("%d.%m.%y %H:%M")


def build_settings_screen(
    page: ft.Page,
    con: Any,
    file_picker: ft.FilePicker,
    share: ft.Share,
    on_back: Callable[[], None],
    on_restore: Callable[[ft.ControlEvent], Awaitable[None]],
) -> ft.Control:
    db_path = db.get_db_path()

    def show_notice(message: str) -> None:
        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(SETTINGS_TITLE),
                content=ft.Text(message),
                actions=[
                    ft.TextButton(
                        content=CLOSE,
                        on_click=lambda _: page.pop_dialog(),
                        height=48,
                    )
                ],
            )
        )

    def update_backup_time() -> None:
        info = settings_service.get_about_info(con, db_path)
        backup_time.value = (
            f"{BACKUP_TIME}: {_display_backup_time(info['last_backup'])}"
        )
        page.update()

    async def save_backup(_: ft.ControlEvent) -> None:
        try:
            backup_time = datetime.now(timezone.utc)
            data = backup_service.backup_bytes(con, backup_time)
            path = await file_picker.save_file(
                dialog_title=BACKUP_SAVE,
                file_name=backup_service.backup_filename(),
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["db"],
                src_bytes=data,
            )
            if path:
                settings_service.set_last_backup_time(con, backup_time)
                update_backup_time()
                show_notice(BACKUP_SAVED)
        except (OSError, sqlite3.Error, ValueError):
            show_notice(BACKUP_FAILED)

    async def share_backup(_: ft.ControlEvent) -> None:
        try:
            backup_time = datetime.now(timezone.utc)
            data = backup_service.backup_bytes(con, backup_time)
            result = await share.share_files(
                [
                    ft.ShareFile.from_bytes(
                        data,
                        mime_type="application/vnd.sqlite3",
                        name=backup_service.backup_filename(),
                    )
                ],
                title=BACKUP_SHARE,
            )
            if result.status == ft.ShareResultStatus.DISMISSED:
                return
            settings_service.set_last_backup_time(con, backup_time)
            update_backup_time()
            show_notice(BACKUP_SHARED)
        except (OSError, sqlite3.Error, ValueError):
            show_notice(BACKUP_SHARE_FAILED)

    async def export_all(_: ft.ControlEvent) -> None:
        try:
            data = export_service.build_all_data_csv(con)
            result = await file_picker.save_file(
                dialog_title=EXPORT_ALL_DATA,
                file_name=f"gtm-data-{datetime.now():%Y%m%d}.csv",
                file_type=ft.FilePickerFileType.CUSTOM,
                allowed_extensions=["csv"],
                src_bytes=data,
            )
            if result:
                show_notice(EXPORT_ALL_SUCCESS)
        except (OSError, sqlite3.Error, ValueError):
            show_notice(EXPORT_ALL_FAILED)

    def open_change_pin(_: ft.ControlEvent) -> None:
        current_pin = ft.TextField(
            label=CHANGE_PIN_CURRENT,
            password=True,
            can_reveal_password=True,
            keyboard_type=ft.KeyboardType.NUMBER,
            max_length=4,
        )
        new_pin = ft.TextField(
            label=CHANGE_PIN_NEW,
            password=True,
            can_reveal_password=True,
            keyboard_type=ft.KeyboardType.NUMBER,
            max_length=4,
        )
        confirm_pin = ft.TextField(
            label=CHANGE_PIN_CONFIRM,
            password=True,
            can_reveal_password=True,
            keyboard_type=ft.KeyboardType.NUMBER,
            max_length=4,
        )

        def save_pin(_: ft.ControlEvent) -> None:
            try:
                if not settings_service.verify_pin(con, current_pin.value or ""):
                    show_notice(CHANGE_PIN_INCORRECT)
                    return
                if new_pin.value != confirm_pin.value:
                    show_notice(CHANGE_PIN_MISMATCH)
                    return
                settings_service.set_pin(con, new_pin.value or "")
            except ValueError:
                show_notice(CHANGE_PIN_INVALID)
                return
            page.pop_dialog()
            show_notice(CHANGE_PIN_SUCCESS)

        page.show_dialog(
            ft.AlertDialog(
                title=ft.Text(CHANGE_PIN_TITLE),
                content=ft.Column(
                    controls=[current_pin, new_pin, confirm_pin],
                    tight=True,
                    spacing=12,
                ),
                actions=[
                    ft.TextButton(
                        content=CLOSE,
                        on_click=lambda _: page.pop_dialog(),
                        height=48,
                    ),
                    ft.FilledButton(
                        content=CHANGE_PIN,
                        on_click=save_pin,
                        height=48,
                    ),
                ],
            )
        )

    info = settings_service.get_about_info(con, db_path)
    backup_time = ft.Text(
        f"{BACKUP_TIME}: {_display_backup_time(info['last_backup'])}"
    )
    db_size = (
        f"{info['db_size']:,} {ABOUT_BYTES}"
        if info["db_size"] is not None
        else ABOUT_MISSING
    )
    about = card(
        ft.Column(
            controls=[
                ft.Text(APP_NAME, rtl=False),
                ft.Text(f"{ABOUT_VERSION}: {APP_VERSION}", rtl=False),
                ft.Text(f"{ABOUT_DB_SIZE}: {db_size}"),
                ft.Text(f"{ABOUT_BILTI_COUNT}: {info['bilti_count']}"),
                backup_time,
                ft.FilledTonalButton(
                    content=CHANGE_PIN,
                    icon=ft.Icons.PASSWORD_OUTLINED,
                    on_click=open_change_pin,
                    height=48,
                ),
            ],
            spacing=12,
        ),
        title=ABOUT_TITLE,
    )
    backup = card(
        ft.Column(
            controls=[
                ft.FilledButton(
                    content=BACKUP_SAVE,
                    icon=ft.Icons.SAVE_OUTLINED,
                    on_click=save_backup,
                    height=48,
                    expand=True,
                ),
                ft.OutlinedButton(
                    content=BACKUP_SHARE,
                    icon=ft.Icons.SHARE_OUTLINED,
                    on_click=share_backup,
                    height=48,
                    expand=True,
                ),
                ft.OutlinedButton(
                    content=RESTORE_ACTION,
                    icon=ft.Icons.FOLDER_OPEN_OUTLINED,
                    on_click=on_restore,
                    height=48,
                    expand=True,
                ),
            ],
            spacing=8,
        ),
        title=BACKUP_TITLE,
    )
    export = card(
        ft.FilledTonalButton(
            content=EXPORT_ALL_DATA,
            icon=ft.Icons.DOWNLOAD_OUTLINED,
            on_click=export_all,
            height=48,
            expand=True,
        )
    )

    return ft.Column(
        controls=[
            ft.Row(
                controls=[
                    ft.IconButton(
                        icon=ft.Icons.ARROW_BACK,
                        tooltip=SETTINGS_TITLE,
                        width=48,
                        height=48,
                        on_click=lambda _: on_back(),
                    ),
                    section_title(SETTINGS_TITLE),
                ],
                spacing=8,
            ),
            backup,
            export,
            about,
        ],
        spacing=12,
        expand=True,
        scroll=ft.ScrollMode.AUTO,
    )
