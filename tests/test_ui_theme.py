import pytest

import flet as ft
from strings_ur import STATUS_CLEAR, STATUS_GARI_BAQI, STATUS_PARTY_BAQI
from strings_en import ENTRY_TITLE
from ui.theme import status_chip
from ui.localization import localize_control


@pytest.mark.parametrize(
    ("status", "label", "foreground", "background"),
    [
        ("Clear", STATUS_CLEAR, ft.Colors.GREEN_800, ft.Colors.GREEN_50),
        ("Gari baqi", STATUS_GARI_BAQI, ft.Colors.ORANGE_900, ft.Colors.ORANGE_50),
        ("Party baqi", STATUS_PARTY_BAQI, ft.Colors.RED_800, ft.Colors.RED_50),
    ],
)
def test_status_chip_uses_status_color(status, label, foreground, background):
    chip = status_chip(status)
    assert chip.content.value == label
    assert chip.content.color == foreground
    assert chip.bgcolor == background


def test_status_chip_rejects_unknown_status():
    with pytest.raises(ValueError):
        status_chip("unknown")


def test_localization_changes_visible_control_text():
    control = ft.Text("نئی بلٹی")
    localize_control(control, "en")
    assert control.value == ENTRY_TITLE
