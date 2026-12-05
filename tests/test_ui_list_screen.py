import asyncio
from types import SimpleNamespace

import flet as ft

from services import bilti_service
from strings_ur import (
    LIST_APPLY_FILTERS,
    LIST_DATE_FROM,
    LIST_DATE_TO,
    LIST_FILTER_TITLE,
    LIST_TITLE,
)
from ui.list_screen import PAGE_SIZE, build_list_screen


class FakePage:
    def __init__(self):
        self.dialogs = []

    def update(self, *_):
        pass

    def show_dialog(self, dialog):
        self.dialogs.append(dialog)

    def pop_dialog(self):
        return self.dialogs.pop() if self.dialogs else None


def controls(root):
    seen = set()
    pending = [root]
    while pending:
        control = pending.pop()
        if id(control) in seen:
            continue
        seen.add(id(control))
        yield control
        pending.extend(getattr(control, "controls", []) or [])
        pending.extend(getattr(control, "actions", []) or [])
        content = getattr(control, "content", None)
        if isinstance(content, ft.Control):
            pending.append(content)


def find(root, predicate):
    return next(control for control in controls(root) if predicate(control))


def test_list_opens_selected_record_and_requests_fifty_rows(con, own, monkeypatch):
    bilti_id = bilti_service.create_bilti(
        con,
        {
            "bilti_no": 8,
            "date": "2023-07-18",
            "vehicle_no": "ABC 123",
            "from_stop": "Lahore",
            "to_stop": "Karachi",
            "broker_id": own,
            "kiraya": 1000,
            "advance": 0,
            "commission": 0,
        },
    )
    requested = []
    search = bilti_service.search

    def observe_search(*args, **kwargs):
        requested.append((kwargs.get("limit"), kwargs.get("offset")))
        return search(*args, **kwargs)

    monkeypatch.setattr(bilti_service, "search", observe_search)
    opened = []
    screen = build_list_screen(FakePage(), con, opened.append, lambda: None)

    assert requested == [(PAGE_SIZE, 0)]
    assert any(
        isinstance(control, ft.Text) and control.value == LIST_TITLE
        for control in controls(screen)
    )
    card_container = find(
        screen,
        lambda control: isinstance(control, ft.Container)
        and getattr(control, "on_click", None) is not None,
    )
    card_container.on_click(None)
    assert opened == [bilti_id]


def test_search_debounce_uses_latest_text(con, monkeypatch):
    searches = []

    def observe_search(*args, **kwargs):
        assert args
        searches.append(kwargs)
        return []

    monkeypatch.setattr(bilti_service, "search", observe_search)
    screen = build_list_screen(FakePage(), con, lambda _: None, lambda: None)
    searches.clear()
    search_bar = find(screen, lambda control: isinstance(control, ft.SearchBar))

    async def type_searches():
        search_bar.value = "first"
        await search_bar.on_change(SimpleNamespace(control=search_bar))
        search_bar.value = "latest"
        await search_bar.on_change(SimpleNamespace(control=search_bar))
        await asyncio.sleep(0.4)

    asyncio.run(type_searches())

    assert len(searches) == 1
    assert searches[0]["text"] == "latest"


def test_list_filter_bottom_sheet_applies_date_range(con, own):
    bilti_service.create_bilti(
        con,
        {
            "bilti_no": 1,
            "date": "2023-07-18",
            "vehicle_no": "ABC 123",
            "broker_id": own,
            "kiraya": 1000,
            "advance": 0,
            "commission": 0,
        },
    )
    bilti_service.create_bilti(
        con,
        {
            "bilti_no": 2,
            "date": "2023-08-18",
            "vehicle_no": "DEF 456",
            "broker_id": own,
            "kiraya": 1000,
            "advance": 0,
            "commission": 0,
        },
    )
    page = FakePage()
    screen = build_list_screen(page, con, lambda _: None, lambda: None)
    find(screen, lambda control: isinstance(control, ft.SearchBar)).bar_trailing[
        0
    ].on_click(None)
    sheet = page.dialogs[-1]
    assert any(
        isinstance(control, ft.Text) and control.value == LIST_FILTER_TITLE
        for control in controls(sheet)
    )
    find(sheet, lambda control: getattr(control, "label", None) == LIST_DATE_FROM).value = (
        "01.07.23"
    )
    find(sheet, lambda control: getattr(control, "label", None) == LIST_DATE_TO).value = (
        "31.07.23"
    )
    find(
        sheet,
        lambda control: getattr(control, "content", None) == LIST_APPLY_FILTERS,
    ).on_click(None)

    numbers = [
        control.value
        for control in controls(screen)
        if isinstance(control, ft.Text) and control.rtl is False
    ]
    assert "1" in numbers
    assert "2" not in numbers
