"""Material 3 theme and reusable UI components."""

from typing import Optional, Union

import flet as ft

from brand import PRIMARY_SEED
from strings_ur import STATUS_CLEAR, STATUS_GARI_BAQI, STATUS_PARTY_BAQI
from ui.format import format_money

BODY_FONT = "Noto Sans Arabic"
HEADING_FONT = "Noto Nastaliq Urdu"


def configure_page(page: ft.Page) -> None:
    page.theme_mode = ft.ThemeMode.LIGHT
    page.theme = ft.Theme(
        color_scheme_seed=PRIMARY_SEED,
        use_material3=True,
        font_family=BODY_FONT,
        card_theme=ft.CardTheme(
            elevation=1,
            shape=ft.RoundedRectangleBorder(radius=16),
        ),
    )
    page.fonts = {
        BODY_FONT: "fonts/NotoSansArabic[wdth,wght].ttf",
        HEADING_FONT: "fonts/NotoNastaliqUrdu[wght].ttf",
    }
    page.rtl = True


def card(content: ft.Control, title: Optional[str] = None) -> ft.Card:
    children = []
    if title is not None:
        children.append(ft.Text(title, size=18, weight=ft.FontWeight.W_600))
    children.append(content)
    return ft.Card(
        content=ft.Container(
            padding=16,
            content=ft.Column(controls=children, spacing=12),
        ),
        elevation=1,
        shape=ft.RoundedRectangleBorder(radius=16),
    )


def section_title(text: str) -> ft.Text:
    return ft.Text(
        text,
        size=24,
        weight=ft.FontWeight.BOLD,
        font_family=HEADING_FONT,
    )


def stat_card(label: str, value: Union[int, str], color: str) -> ft.Card:
    display_value = format_money(value) if isinstance(value, int) else value
    return card(
        ft.Column(
            controls=[
                ft.Text(label, size=14),
                ft.Text(
                    display_value,
                    size=24,
                    weight=ft.FontWeight.BOLD,
                    color=color,
                    font_family=BODY_FONT,
                    rtl=False,
                ),
            ],
            spacing=8,
        )
    )


def status_chip(status: str) -> ft.Container:
    normalized = status.strip().casefold().replace("_", " ")
    status_styles = {
        "clear": (STATUS_CLEAR, ft.Colors.GREEN_800, ft.Colors.GREEN_50),
        "gari baqi": (STATUS_GARI_BAQI, ft.Colors.ORANGE_900, ft.Colors.ORANGE_50),
        "party baqi": (STATUS_PARTY_BAQI, ft.Colors.RED_800, ft.Colors.RED_50),
    }
    if normalized not in status_styles:
        raise ValueError(f"Unknown status: {status}")
    label, foreground, background = status_styles[normalized]
    return ft.Container(
        padding=ft.Padding.symmetric(horizontal=12, vertical=6),
        border_radius=24,
        bgcolor=background,
        content=ft.Text(label, color=foreground, size=13),
    )
