import flet as ft

from services import bilti_service
from strings_ur import (
    DETAIL_AUDIT_PAYMENT,
    DETAIL_DELETE,
    DETAIL_OVERPAID,
    DETAIL_PAY_DRIVER,
    DETAIL_PAYMENT_AMOUNT,
    DETAIL_PAYMENT_DATE,
    ENTRY_CONFIRM,
)
from ui.detail_screen import build_detail_screen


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


def make_bilti(con, own):
    return bilti_service.create_bilti(
        con,
        {
            "bilti_no": 1,
            "date": "2023-07-18",
            "vehicle_no": "ABC 123",
            "goods": "Cotton",
            "from_stop": "Lahore",
            "to_stop": "Karachi",
            "broker_id": own,
            "kiraya": 61000,
            "advance": 51000,
            "commission": 3000,
        },
    )


def test_detail_add_payment_warns_when_overpaid_and_refreshes(con, own):
    bilti_id = make_bilti(con, own)
    page = FakePage()
    refreshes = []
    screen = build_detail_screen(
        page,
        con,
        bilti_id,
        lambda: None,
        lambda _: None,
        lambda: None,
        lambda: refreshes.append(True),
    )
    find(
        screen,
        lambda control: getattr(control, "content", None) == DETAIL_PAY_DRIVER,
    ).on_click(None)
    dialog = page.dialogs[-1]
    find(dialog, lambda control: getattr(control, "label", None) == DETAIL_PAYMENT_AMOUNT).value = (
        "70000"
    )
    find(dialog, lambda control: getattr(control, "label", None) == DETAIL_PAYMENT_DATE).value = (
        "20.07.23"
    )
    find(
        dialog,
        lambda control: getattr(control, "content", None) == ENTRY_CONFIRM,
    ).on_click(None)

    assert refreshes == [True]
    assert page.dialogs[-1].content.value == DETAIL_OVERPAID
    assert bilti_service.get_bilti(con, bilti_id)["gari_baqaya"] == -12000

    refreshed = build_detail_screen(
        page, con, bilti_id, lambda: None, lambda _: None, lambda: None, lambda: None
    )
    assert any(
        isinstance(control, ft.ListTile)
        and control.title.value == DETAIL_AUDIT_PAYMENT
        for control in controls(refreshed)
    )


def test_detail_delete_confirms_soft_delete(con, own):
    bilti_id = make_bilti(con, own)
    page = FakePage()
    deleted = []
    screen = build_detail_screen(
        page,
        con,
        bilti_id,
        lambda: None,
        lambda _: None,
        lambda: deleted.append(True),
        lambda: None,
    )

    find(
        screen,
        lambda control: getattr(control, "content", None) == DETAIL_DELETE,
    ).on_click(None)
    find(
        page.dialogs[-1],
        lambda control: getattr(control, "content", None) == DETAIL_DELETE,
    ).on_click(None)

    assert deleted == [True]
    assert bilti_service.search(con) == []
    assert bilti_service.get_audit(con, "bilti", bilti_id)[-1]["action"] == "delete"
