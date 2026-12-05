import flet as ft
from types import SimpleNamespace

from services import bilti_service
from strings_ur import (
    ENTRY_ADVANCE,
    ENTRY_BROKER,
    ENTRY_BROKER_NAME,
    ENTRY_CONFIRM,
    ENTRY_CONTINUE_DUPLICATE,
    ENTRY_DUPLICATE_TITLE,
    ENTRY_INVALID,
    ENTRY_KIRAYA,
    ENTRY_NEW_BROKER,
    ENTRY_SAVE_NEW,
    ENTRY_SAVE,
    ENTRY_USE_NEXT_NO,
    ENTRY_VEHICLE,
    ENTRY_WEIGHT,
)
from ui.entry_screen import build_entry_screen
from ui.format import format_date


class FakePage:
    def __init__(self):
        self.overlay = []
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


def field(root, label):
    return find(root, lambda control: getattr(control, "label", None) == label)


def button(root, label):
    return find(root, lambda control: getattr(control, "content", None) == label)


def test_entry_summary_updates_and_warns_for_overpayment(con):
    page = FakePage()
    screen = build_entry_screen(page, con)
    hire = field(screen, ENTRY_KIRAYA)
    advance = field(screen, "ایڈوانس (روپے)")
    commission = field(screen, "کمیشن (روپے)")
    hire.value, advance.value, commission.value = "1000", "1100", "0"
    hire.on_change(None)

    gari = find(screen, lambda control: isinstance(control, ft.Text)
                and control.value == "1,000")
    party = find(screen, lambda control: isinstance(control, ft.Text)
                 and control.value == "-100")
    warning = find(screen, lambda control: isinstance(control, ft.Text)
                   and control.value == "کمیشن یا ایڈوانس کرائے سے زیادہ نہیں ہو سکتا۔")
    assert gari.color == ft.Colors.RED_800
    assert party.color == ft.Colors.RED_800
    assert warning.visible

    advance.value, commission.value = "500", "100"
    commission.on_change(None)
    assert find(screen, lambda control: isinstance(control, ft.Text)
                and control.value == "900").color == ft.Colors.GREEN_800
    assert find(screen, lambda control: isinstance(control, ft.Text)
                and control.value == "500").color == ft.Colors.GREEN_800

    commission.value = "1100"
    commission.on_change(None)
    assert find(screen, lambda control: isinstance(control, ft.Text)
                and control.value == "-100").color == ft.Colors.RED_800


def test_copy_previous_preserves_number_and_date(con, own):
    bilti_service.create_bilti(
        con,
        {
            "bilti_no": 1,
            "date": "2026-12-01",
            "vehicle_no": "ABC 123",
            "goods": "Cotton",
            "from_stop": "Lahore",
            "to_stop": "Karachi",
            "weight_ton": 20,
            "broker_id": own,
            "kiraya": 1000,
            "advance": 0,
            "commission": 0,
        },
    )
    page = FakePage()
    screen = build_entry_screen(page, con)
    number = field(screen, "بلٹی نمبر")
    date_field = field(screen, "تاریخ")
    original_date = date_field.value
    number.value = "55"

    button(screen, "پچھلی سے کاپی").on_click(None)

    assert number.value == "55"
    assert date_field.value == original_date
    assert field(screen, ENTRY_VEHICLE).value == "ABC 123"
    assert field(screen, "مال").value == "Cotton"
    assert field(screen, "کہاں سے").value == "Lahore"
    assert field(screen, "کہاں تک").value == "Karachi"


def test_suggestions_broker_creation_and_numeric_fields(con, own):
    bilti_service.create_bilti(
        con,
        {
            "bilti_no": 1,
            "date": "2026-12-01",
            "vehicle_no": "ABC 123",
            "weight_ton": 20,
            "broker_id": own,
            "kiraya": 1000,
            "advance": 0,
            "commission": 0,
        },
    )
    page = FakePage()
    screen = build_entry_screen(page, con)

    vehicle = field(screen, ENTRY_VEHICLE)
    assert vehicle.editable
    assert [option.key for option in vehicle.options] == ["ABC 123"]
    for label in ("بلٹی نمبر", ENTRY_WEIGHT, ENTRY_KIRAYA, ENTRY_ADVANCE):
        numeric = field(screen, label)
        assert numeric.keyboard_type == ft.KeyboardType.NUMBER
        assert numeric.input_filter.regex_string == r"^[0-9]*$"
    assert field(screen, ENTRY_ADVANCE).value == "0"
    note = field(screen, "اضافی تفصیل")
    assert note.multiline

    broker = field(screen, ENTRY_BROKER)
    assert broker.options[0].key == str(own)
    assert broker.options[-1].text == ENTRY_NEW_BROKER
    broker.value = "__new_broker__"
    broker.on_select(SimpleNamespace(control=broker))
    name = page.dialogs[-1].content
    assert name.label == ENTRY_BROKER_NAME
    name.value = "Ali Adda"
    button(page.dialogs[-1], ENTRY_CONFIRM).on_click(None)
    assert broker.value != str(own)
    assert any(option.text == "Ali Adda" for option in broker.options)


def test_duplicate_number_can_use_next_and_confirm_save(con, own):
    bilti_service.create_bilti(
        con,
        {
            "bilti_no": 1,
            "date": "2026-12-01",
            "vehicle_no": "ABC 123",
            "weight_ton": 0,
            "broker_id": own,
            "kiraya": 0,
            "advance": 0,
            "commission": 0,
        },
    )
    page = FakePage()
    screen = build_entry_screen(page, con)
    field(screen, "بلٹی نمبر").value = "1"
    field(screen, ENTRY_VEHICLE).value = "ABC 123"

    button(screen, ENTRY_SAVE).on_click(None)
    assert page.dialogs[-1].title.value == ENTRY_DUPLICATE_TITLE

    button(page.dialogs[-1], ENTRY_USE_NEXT_NO).on_click(None)
    assert page.dialogs[-1].title.value != ENTRY_DUPLICATE_TITLE
    button(page.dialogs[-1], ENTRY_CONFIRM).on_click(None)

    saved = bilti_service.search(con)
    assert [row["bilti_no"] for row in saved] == [2, 1]
    assert page.overlay[-1].content.value == "بلٹی محفوظ ہو گئی۔"


def test_duplicate_number_can_continue_after_warning(con, own):
    bilti_service.create_bilti(
        con,
        {
            "bilti_no": 1,
            "date": "2026-12-01",
            "vehicle_no": "ABC 123",
            "weight_ton": 0,
            "broker_id": own,
            "kiraya": 0,
            "advance": 0,
            "commission": 0,
        },
    )
    page = FakePage()
    screen = build_entry_screen(page, con)
    field(screen, "بلٹی نمبر").value = "1"
    field(screen, ENTRY_VEHICLE).value = "ABC 123"

    button(screen, ENTRY_SAVE).on_click(None)
    button(page.dialogs[-1], ENTRY_CONTINUE_DUPLICATE).on_click(None)
    button(page.dialogs[-1], ENTRY_CONFIRM).on_click(None)

    assert len(bilti_service.search(con)) == 2
    assert all(row["bilti_no"] == 1 for row in bilti_service.search(con))


def test_save_and_new_resets_form_but_remembers_date_and_broker(con, own):
    page = FakePage()
    screen = build_entry_screen(page, con)
    date_value = "18.07.23"
    field(screen, "تاریخ").value = date_value
    field(screen, ENTRY_KIRAYA).value = "1000"
    field(screen, ENTRY_VEHICLE).value = "ABC 123"

    button(screen, ENTRY_SAVE).on_click(None)
    button(page.dialogs[-1], ENTRY_CONFIRM).on_click(None)
    button(screen, ENTRY_SAVE_NEW).on_click(None)
    button(page.dialogs[-1], ENTRY_CONFIRM).on_click(None)

    assert field(screen, "بلٹی نمبر").value == "2"
    assert field(screen, "تاریخ").value == date_value
    assert field(screen, ENTRY_ADVANCE).value == "0"
    assert field(screen, ENTRY_VEHICLE).value == ""
    assert bilti_service.get_entry_defaults(con)["broker_id"] == own
    assert bilti_service.get_entry_defaults(con)["date"]
    assert any(control.value == "نئی بلٹی" for control in controls(screen)
               if isinstance(control, ft.Text))


def test_service_value_error_shows_friendly_urdu_message(con):
    page = FakePage()
    screen = build_entry_screen(page, con)
    field(screen, ENTRY_KIRAYA).value = "100"
    field(screen, "کمیشن (روپے)").value = "101"

    button(screen, ENTRY_SAVE).on_click(None)
    button(page.dialogs[-1], ENTRY_CONFIRM).on_click(None)

    assert page.dialogs[-1].content.value == ENTRY_INVALID


def test_edit_mode_loads_existing_entry_and_stored_date(con, own):
    bilti_id = bilti_service.create_bilti(
        con,
        {
            "bilti_no": 9,
            "date": "2026-12-02",
            "vehicle_no": "ABC 123",
            "weight_ton": 10,
            "broker_id": own,
            "kiraya": 1000,
            "advance": 0,
            "commission": 0,
        },
    )
    bilti_service.remember_entry_defaults(con, "2026-12-02", own)

    screen = build_entry_screen(FakePage(), con, bilti_id)

    assert any(control.value == "بلٹی میں ترمیم" for control in controls(screen)
               if isinstance(control, ft.Text))
    assert field(screen, "تاریخ").value == format_date("2026-12-02")
